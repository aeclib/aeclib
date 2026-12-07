from __future__ import annotations

import math
import re
import struct
import zlib
from functools import lru_cache
from pathlib import Path
from typing import Optional, Sequence, Tuple, Union

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

# GRS80 ellipsoid parameters (NAD83 / UTM)
_GRS80_A = 6378137.0
_GRS80_F = 1.0 / 298.257222101
_UTM_K0 = 0.9996


def _paeth_predictor(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


@lru_cache(maxsize=16)
def read_grayscale_png(path: str) -> Tuple[int, int, bytes]:
    """
    Decode an 8-bit, non-interlaced grayscale PNG using Python stdlib only.

    Args:
        path: Resolved filesystem path to the PNG file.

    Returns:
        Tuple of (width, height, pixels) where pixels is row-major bytes of length width * height.
    """
    raw = Path(path).read_bytes()
    if raw[:8] != _PNG_SIGNATURE:
        raise ValueError(f"Not a valid PNG file: {path}")

    pos = 8
    width = 0
    height = 0
    idat_parts = []

    while pos < len(raw):
        length, chunk_type = struct.unpack(">I4s", raw[pos : pos + 8])
        pos += 8
        chunk_data = raw[pos : pos + length]
        pos += length + 4  # skip CRC

        if chunk_type == b"IHDR":
            width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(">IIBBBBB", chunk_data)
            if bit_depth != 8 or color_type != 0 or comp != 0 or filt != 0 or interlace != 0:
                raise ValueError(
                    f"Unsupported PNG format in '{path}': expected 8-bit non-interlaced grayscale, "
                    f"got bit_depth={bit_depth}, color_type={color_type}, interlace={interlace}."
                )
        elif chunk_type == b"IDAT":
            idat_parts.append(chunk_data)
        elif chunk_type == b"IEND":
            break

    if width <= 0 or height <= 0 or not idat_parts:
        raise ValueError(f"Incomplete PNG image data in '{path}'.")

    decompressed = zlib.decompress(b"".join(idat_parts))
    stride = width + 1
    if len(decompressed) != stride * height:
        raise ValueError(f"Unexpected decompressed PNG size in '{path}'.")

    out = bytearray(width * height)
    prev_row = bytearray(width)

    for y in range(height):
        row_start = y * stride
        filter_type = decompressed[row_start]
        src = decompressed[row_start + 1 : row_start + stride]
        cur_row = bytearray(width)

        if filter_type == 0:
            cur_row[:] = src
        elif filter_type == 1:
            left = 0
            for x in range(width):
                left = (src[x] + left) & 0xFF
                cur_row[x] = left
        elif filter_type == 2:
            for x in range(width):
                cur_row[x] = (src[x] + prev_row[x]) & 0xFF
        elif filter_type == 3:
            left = 0
            for x in range(width):
                left = (src[x] + ((left + prev_row[x]) >> 1)) & 0xFF
                cur_row[x] = left
        elif filter_type == 4:
            left = 0
            up_left = 0
            for x in range(width):
                up = prev_row[x]
                left = (src[x] + _paeth_predictor(left, up, up_left)) & 0xFF
                cur_row[x] = left
                up_left = up
        else:
            raise ValueError(f"Unsupported PNG filter type {filter_type} in '{path}'.")

        out[y * width : (y + 1) * width] = cur_row
        prev_row = cur_row

    return width, height, bytes(out)


def parse_utm_epsg(crs: str) -> Tuple[int, bool]:
    """
    Parse a NAD83 (EPSG:269xx) or WGS84 (EPSG:326xx / EPSG:327xx) UTM EPSG code into (zone, northern).
    """
    match = re.fullmatch(r"EPSG:(\d+)", crs.strip().upper())
    if not match:
        raise ValueError(f"Unsupported CRS '{crs}'. Expected a UTM EPSG code (e.g., 'EPSG:26904').")
    code = int(match.group(1))
    if 26901 <= code <= 26960:
        return code - 26900, True
    if 32601 <= code <= 32660:
        return code - 32600, True
    if 32701 <= code <= 32760:
        return code - 32700, False
    raise ValueError(f"CRS '{crs}' is not a supported UTM zone code.")


def wgs84_to_utm(lon: float, lat: float, zone: int, northern: bool = True) -> Tuple[float, float]:
    """
    Project geographic (lon, lat) in decimal degrees to UTM (easting, northing) in meters on GRS80.
    """
    e2 = _GRS80_F * (2.0 - _GRS80_F)
    ep2 = e2 / (1.0 - e2)

    phi = math.radians(lat)
    lam = math.radians(lon)
    lam0 = math.radians((zone - 1) * 6 - 180 + 3)

    sin_phi = math.sin(phi)
    cos_phi = math.cos(phi)
    tan_phi = math.tan(phi)

    n_rad = _GRS80_A / math.sqrt(1.0 - e2 * sin_phi * sin_phi)
    t = tan_phi * tan_phi
    c = ep2 * cos_phi * cos_phi
    a_term = cos_phi * (lam - lam0)

    e4 = e2 * e2
    e6 = e4 * e2
    m_arc = _GRS80_A * (
        (1.0 - e2 / 4.0 - 3.0 * e4 / 64.0 - 5.0 * e6 / 256.0) * phi
        - (3.0 * e2 / 8.0 + 3.0 * e4 / 32.0 + 45.0 * e6 / 1024.0) * math.sin(2.0 * phi)
        + (15.0 * e4 / 256.0 + 45.0 * e6 / 1024.0) * math.sin(4.0 * phi)
        - (35.0 * e6 / 3072.0) * math.sin(6.0 * phi)
    )

    a2 = a_term * a_term
    a3 = a2 * a_term
    a4 = a2 * a2
    a5 = a4 * a_term
    a6 = a4 * a2

    easting = 500000.0 + _UTM_K0 * n_rad * (
        a_term
        + (1.0 - t + c) * a3 / 6.0
        + (5.0 - 18.0 * t + t * t + 72.0 * c - 58.0 * ep2) * a5 / 120.0
    )

    northing = _UTM_K0 * (
        m_arc
        + n_rad
        * tan_phi
        * (
            a2 / 2.0
            + (5.0 - t + 9.0 * c + 4.0 * c * c) * a4 / 24.0
            + (61.0 - 58.0 * t + t * t + 600.0 * c - 330.0 * ep2) * a6 / 720.0
        )
    )
    if not northern:
        northing += 10000000.0

    return easting, northing


def _projected_to_pixel(
    bounds_projected: Sequence[float],
    width: int,
    height: int,
    easting: float,
    northing: float,
) -> Optional[Tuple[float, float]]:
    min_e, min_n, max_e, max_n = bounds_projected
    if easting < min_e or easting > max_e or northing < min_n or northing > max_n:
        return None
    px = ((easting - min_e) / (max_e - min_e)) * width - 0.5
    py = ((max_n - northing) / (max_n - min_n)) * height - 0.5
    px = max(0.0, min(float(width - 1), px))
    py = max(0.0, min(float(height - 1), py))
    return px, py


def sample_categorical_grid(
    png_path: Union[str, Path],
    bounds_projected: Sequence[float],
    easting: float,
    northing: float,
    nodata: int = 0,
) -> Optional[int]:
    """Sample a categorical 8-bit grayscale PNG grid using nearest-neighbor lookup."""
    width, height, pixels = read_grayscale_png(str(Path(png_path).resolve()))
    coords = _projected_to_pixel(bounds_projected, width, height, easting, northing)
    if coords is None:
        return None
    ix = int(round(coords[0]))
    iy = int(round(coords[1]))
    code = pixels[iy * width + ix]
    if code == nodata:
        return None
    return code


def sample_continuous_grid(
    png_path: Union[str, Path],
    bounds_projected: Sequence[float],
    easting: float,
    northing: float,
    scale: float = 0.01,
    nodata: int = 0,
) -> Optional[float]:
    """Sample a continuous 8-bit grayscale PNG grid using nodata-aware bilinear interpolation."""
    width, height, pixels = read_grayscale_png(str(Path(png_path).resolve()))
    coords = _projected_to_pixel(bounds_projected, width, height, easting, northing)
    if coords is None:
        return None

    px, py = coords
    x0 = int(math.floor(px))
    y0 = int(math.floor(py))
    x1 = min(width - 1, x0 + 1)
    y1 = min(height - 1, y0 + 1)
    fx = px - x0
    fy = py - y0

    corners = (
        (pixels[y0 * width + x0], (1.0 - fx) * (1.0 - fy)),
        (pixels[y0 * width + x1], fx * (1.0 - fy)),
        (pixels[y1 * width + x0], (1.0 - fx) * fy),
        (pixels[y1 * width + x1], fx * fy),
    )

    w_sum = 0.0
    v_sum = 0.0
    for val, weight in corners:
        if val != nodata and weight > 0.0:
            v_sum += val * weight
            w_sum += weight

    if w_sum <= 0.0:
        return None

    return round((v_sum / w_sum) * scale, 2)
