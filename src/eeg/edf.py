"""Minimal, dependency-light EDF/EDF+ reader.

The NEMAR nm000114 files are EDF+ with one data record per second.  A full
MNE install is not required (and may not have wheels for the local Python), so
this module parses the fixed-width EDF header and the interleaved int16 data
records directly.

Two quirks of this dataset are handled explicitly
-------------------------------------------------
1. **Field-major channel header.**  The files do not use the textbook layout
   (one 256-byte block per signal).  They store one *field block* per field type
   across all signals: n x 16-byte labels, then n x 80-byte transducers, then
   n x 8-byte physical dimensions, ...  The total is still 256 bytes per signal,
   so the header length and data offset are unchanged and a naive parser
   silently mis-reads channel names.  Verified against the file size:
   6144 + 300*23*256*2 == 3,538,944 bytes.

2. **Annotation channel occupies a data slot.**  ``EDF Annotations`` is one of
   the 23 signals, so every data record contains 23*256 int16 values.  A parser
   that drops the annotation channel from the channel list and then reshapes
   the data will silently de-interleave the signal.  The header therefore keeps
   *all* channels (with an ``is_annotation`` flag) and only filters for output.

Public API
----------
read_header(path) -> EdfHeader
read_signals(path, channels=None) -> (data, sfreq, labels, header)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

HEADER_BYTES = 256
CHANNEL_HEADER_BYTES = 256
SIGNAL_DTYPE = np.dtype("<i2")

#: 19 scalp electrodes of the international 10-20 system used by nm000114.
SCALP_10_20 = (
    "Fp1", "F3", "C3", "P3", "O1",
    "F7", "T3", "T5",
    "Fz",
    "Fp2", "F4", "C4", "P4", "O2",
    "F8", "T4", "T6",
    "Cz",
    "Pz",
)

#: Non-scalp derivations present in some files (never model input).
NON_SCALP_LABELS = ("A2-A1", "23A-23R", "24A-24R")
ANNOTATION_LABELS = ("EDF Annotations", "BDF Annotations")

_DIMENSION_PATTERN = re.compile(r"^(u|µ|m|n)?[vV]$|^degC$|^%$|^bpm$", re.IGNORECASE)


class EdfError(RuntimeError):
    pass


@dataclass
class EdfChannel:
    label: str
    transducer: str
    physical_dim: str
    physical_min: float
    physical_max: float
    digital_min: float
    digital_max: float
    prefiltering: str
    n_samples_per_record: int
    raw_label: str = ""
    is_annotation: bool = False

    @property
    def is_scalp_10_20(self) -> bool:
        return self.label in SCALP_10_20

    def to_physical(self, digital: np.ndarray) -> np.ndarray:
        dmin, dmax = self.digital_min, self.digital_max
        pmin, pmax = self.physical_min, self.physical_max
        if dmax == dmin:
            raise EdfError(f"channel {self.label}: digital min == max")
        scale = (pmax - pmin) / (dmax - dmin)
        return (digital.astype(np.float64) - dmin) * scale + pmin


@dataclass
class EdfHeader:
    path: str
    n_channels: int          # all channels in the file, annotation included
    n_records: int
    record_duration: float
    n_signal_channels: int   # excludes annotation channels
    header_bytes: int
    channels: list[EdfChannel] = field(default_factory=list)  # all, in data order
    start_date: str = ""
    start_time: str = ""
    patient_field: str = ""
    recording_field: str = ""
    file_size: int = 0
    reserved: str = ""
    header_layout: str = ""

    @property
    def sfreq(self) -> float:
        if not self.channels or not self.record_duration:
            return float("nan")
        return self.channels[0].n_samples_per_record / self.record_duration

    @property
    def duration_sec(self) -> float:
        return self.n_records * self.record_duration

    @property
    def signal_channels(self) -> list[EdfChannel]:
        return [c for c in self.channels if not c.is_annotation]

    @property
    def labels(self) -> list[str]:
        """Normalised labels of the non-annotation (signal) channels."""
        return [c.label for c in self.channels if not c.is_annotation]

    @property
    def all_labels(self) -> list[str]:
        return [c.label for c in self.channels]

    def scalp_indices(self) -> list[int]:
        return [i for i, c in enumerate(self.channels) if c.is_scalp_10_20]

    def non_scalp_channels(self) -> list[str]:
        return [c.label for c in self.signal_channels if not c.is_scalp_10_20]

    def annotation_channel_count(self) -> int:
        return sum(1 for c in self.channels if c.is_annotation)


def _ascii(chunk: bytes) -> str:
    return chunk.decode("latin-1").strip("\x00 ").strip()


def _fnum(text: str) -> float:
    text = text.strip()
    if not text:
        return float("nan")
    try:
        return float(text)
    except ValueError:
        return float("nan")


def _inum(text: str, default: int = 0) -> int:
    value = _fnum(text)
    if not np.isfinite(value):
        return default
    return int(value)


def _normalise_label(label: str) -> str:
    """'EEG Fp1-LE' -> 'Fp1'; 'EEG A2-A1' -> 'A2-A1'.

    The nm000114 files suffix the linked-ear reference onto the label
    (``-LE``); the BIDS sidecars drop it, so drop it here too.  Bipolar names
    such as ``A2-A1`` are preserved.
    """
    text = label.strip()
    text = re.sub(r"^(EEG|POL|SEEG)\s+", "", text, flags=re.IGNORECASE).strip()
    text = re.sub(r"-(LE|RE|REF)$", "", text, flags=re.IGNORECASE).strip()
    return text


def _is_valid_channel_set(chans: list[EdfChannel]) -> str | None:
    """Return None when the parsed set is plausible, else a reason string."""
    if not chans:
        return "no channels parsed"
    if any(c.n_samples_per_record <= 0 for c in chans):
        return "missing samples-per-record"
    if any(not np.isfinite(c.physical_min) or not np.isfinite(c.physical_max) for c in chans):
        return "missing physical min/max"
    if any(c.digital_max == c.digital_min for c in chans):
        return "digital min == digital max"
    dims = [c.physical_dim for c in chans if not c.is_annotation]
    if not dims or not all(_DIMENSION_PATTERN.match(d or "") for d in dims):
        return f"implausible physical dimensions {sorted(set(dims))}"
    return None


def _parse_standard(raw: bytes, n_channels: int) -> list[EdfChannel]:
    def f(at: int, width: int, idx: int) -> str:
        start = idx * CHANNEL_HEADER_BYTES + at
        return _ascii(raw[start:start + width])

    return [
        EdfChannel(
            label=_normalise_label(f(0, 16, i)),
            raw_label=f(0, 16, i),
            transducer=f(16, 80, i),
            physical_dim=f(96, 8, i),
            physical_min=_fnum(f(104, 8, i)),
            physical_max=_fnum(f(112, 8, i)),
            digital_min=_fnum(f(120, 8, i)),
            digital_max=_fnum(f(128, 8, i)),
            prefiltering=f(136, 80, i),
            n_samples_per_record=_inum(f(216, 8, i), -1),
        )
        for i in range(n_channels)
    ]


def _parse_field_major(raw: bytes, n_channels: int) -> list[EdfChannel]:
    """Field blocks concatenated across signals (layout used by nm000114)."""
    spec = (
        ("label", 16),
        ("transducer", 80),
        ("physical_dim", 8),
        ("physical_min", 8),
        ("physical_max", 8),
        ("digital_min", 8),
        ("digital_max", 8),
        ("prefiltering", 80),
        ("n_samples_per_record", 8),
        ("reserved", 32),
    )
    offsets: dict[str, int] = {}
    cursor = 0
    for name, width in spec:
        offsets[name] = cursor
        cursor += width * n_channels
    if cursor != CHANNEL_HEADER_BYTES * n_channels:
        raise EdfError(f"field-major layout size mismatch: {cursor}")

    chans: list[EdfChannel] = []
    for i in range(n_channels):
        def f(name: str, width: int) -> str:
            start = offsets[name] + i * width
            return _ascii(raw[start:start + width])

        raw_label = f("label", 16)
        nsamp = _fnum(f("n_samples_per_record", 8))
        chans.append(
            EdfChannel(
                label=_normalise_label(raw_label),
                raw_label=raw_label,
                transducer=f("transducer", 80),
                physical_dim=f("physical_dim", 8),
                physical_min=_fnum(f("physical_min", 8)),
                physical_max=_fnum(f("physical_max", 8)),
                digital_min=_fnum(f("digital_min", 8)),
                digital_max=_fnum(f("digital_max", 8)),
                prefiltering=f("prefiltering", 80),
                n_samples_per_record=int(nsamp) if np.isfinite(nsamp) else -1,
            )
        )
    return chans


def _mark_annotations(chans: list[EdfChannel]) -> None:
    for c in chans:
        if c.raw_label.strip() in ANNOTATION_LABELS or c.label in ANNOTATION_LABELS:
            c.is_annotation = True


def _read_raw_header(path: Path) -> tuple[bytes, bytes, list[EdfChannel], str]:
    size = path.stat().st_size
    with path.open("rb") as fh:
        fixed = fh.read(HEADER_BYTES)
        if len(fixed) < HEADER_BYTES:
            raise EdfError(f"{path}: file shorter than EDF header")
        version = _ascii(fixed[0:8])
        if not version.startswith("0"):
            raise EdfError(f"{path}: not an EDF file (version={version!r})")
        n_channels = int(_ascii(fixed[252:256]) or 0)
        if n_channels <= 0:
            raise EdfError(f"{path}: invalid channel count {n_channels}")
        raw = fh.read(CHANNEL_HEADER_BYTES * n_channels)
        if len(raw) < CHANNEL_HEADER_BYTES * n_channels:
            raise EdfError(f"{path}: truncated channel header")

    standard = _parse_standard(raw, n_channels)
    _mark_annotations(standard)
    reason = _is_valid_channel_set(standard)
    if reason is None:
        layout, channels = "standard", standard
    else:
        field_major = _parse_field_major(raw, n_channels)
        _mark_annotations(field_major)
        reason2 = _is_valid_channel_set(field_major)
        if reason2 is not None:
            raise EdfError(
                f"{path}: cannot parse channel header "
                f"(standard: {reason}; field-major: {reason2})"
            )
        layout, channels = "field-major", field_major
    return fixed, raw, channels, layout


def read_header(path: str | Path) -> EdfHeader:
    path = Path(path)
    fixed, _raw, channels, layout = _read_raw_header(path)
    signal = [c for c in channels if not c.is_annotation]
    return EdfHeader(
        path=str(path),
        n_channels=len(channels),
        n_records=_inum(_ascii(fixed[236:244]), 0),
        record_duration=_fnum(_ascii(fixed[244:252])),
        n_signal_channels=len(signal),
        header_bytes=_inum(_ascii(fixed[184:192]), HEADER_BYTES),
        channels=channels,
        start_date=_ascii(fixed[168:176]),
        start_time=_ascii(fixed[176:184]),
        patient_field=_ascii(fixed[8:88]),
        recording_field=_ascii(fixed[88:168]),
        file_size=path.stat().st_size,
        reserved=_ascii(fixed[192:236]),
        header_layout=layout,
    )


def read_signals(
    path: str | Path,
    channels: list[str] | None = None,
    max_seconds: float | None = None,
    header: EdfHeader | None = None,
) -> tuple[np.ndarray, float, list[str], EdfHeader]:
    """Read an EDF file and return ``(data_uv[n_ch, n_samp], sfreq, labels, header)``.

    ``channels`` selects signal channels by normalised label (e.g.
    ``["Fp1", "O1"]``).  ``None`` returns every signal channel, including the
    non-scalp bipolar derivations.  Annotation channels are never returned.
    """
    header = header or read_header(path)
    if not header.channels:
        raise EdfError(f"{path}: no channels")

    counts = {c.n_samples_per_record for c in header.channels}
    if len(counts) != 1:
        raise EdfError(f"{path}: non-uniform samples/record {sorted(counts)}")
    spr = counts.pop()
    sfreq = spr / header.record_duration if header.record_duration else float("nan")

    n_records = header.n_records
    n_all = len(header.channels)          # annotation channels included
    frame = n_all * spr
    if n_records <= 0:
        n_records = (header.file_size - header.header_bytes) // (frame * SIGNAL_DTYPE.itemsize)
    n_samp_total = n_records * spr
    if max_seconds is not None:
        n_samp_total = min(n_samp_total, int(round(max_seconds * sfreq)))
        n_records = int(np.ceil(n_samp_total / spr))

    raw = np.fromfile(path, dtype=SIGNAL_DTYPE, count=n_records * frame,
                      offset=header.header_bytes)
    if raw.size < n_records * frame:
        raise EdfError(
            f"{path}: truncated data records (got {raw.size}, expected {n_records * frame})"
        )
    digital = raw.reshape(n_records, n_all, spr)
    digital = digital.transpose(1, 0, 2).reshape(n_all, -1)[:, :n_samp_total]

    # select the output channels among the signal (non-annotation) channels
    signal_idx = [i for i, c in enumerate(header.channels) if not c.is_annotation]
    if channels is None:
        keep = signal_idx
        labels = [header.channels[i].label for i in keep]
    else:
        wanted = [str(c).strip() for c in channels]
        lookup = {header.channels[i].label: i for i in signal_idx}
        missing = [w for w in wanted if w not in lookup]
        if missing:
            raise EdfError(f"{path}: requested channels missing: {missing}")
        keep = [lookup[w] for w in wanted]
        labels = wanted

    out = np.empty((len(keep), digital.shape[1]), dtype=np.float32)
    for row, idx in enumerate(keep):
        out[row] = header.channels[idx].to_physical(digital[idx])
    return out, float(sfreq), labels, header


__all__ = [
    "EdfChannel",
    "EdfHeader",
    "EdfError",
    "SCALP_10_20",
    "NON_SCALP_LABELS",
    "ANNOTATION_LABELS",
    "read_header",
    "read_signals",
]
