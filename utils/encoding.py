"""Text file encoding auto-detection for UTF-8, GBK/GB18030, and Big5."""

from __future__ import annotations

import codecs
from pathlib import Path

from utils.logger import get_logger

logger = get_logger(__name__)

# High-frequency CJK characters useful for distinguishing GBK vs Big5 when both decode cleanly
_COMMON_CJK_CHARS = set(
    "的一是不了人我在有他這為之大來以個中上們到說國和地也子時道出而要於就下得可你年生自會那後能對著事其裡所去行過家十用發天如然作方成者多日都三小軍二無同麼經法當起與好看學進種將還分此心前面又定見只主沒公從"
    "这一是不了人我在有他为之大来以个中上们到说国和地也子时道出而要于就下得可你年生自会那后能对着事其里所去行过家十用发天如然作方成者多日都三小军二无同么经法当起与好看学进种将还分此心前面又定见只主没公从"
    "章回節节卷序楔尾前後后男女老少江湖仙劍剑魔龍龙神山海城門门風风雲云雨雪星月花草"
    "！，。？：；「」『』《》（）、“”"
)


class EncodingDetectionError(RuntimeError):
    """Raised when a text file cannot be decoded with any supported encoding."""


def _score_decoded_text(text: str) -> float:
    """Score decoded text likelihood based on common CJK/ASCII ratio and low control-char noise."""
    if not text:
        return 0.0

    sample = text[:8000]
    total = len(sample)
    good = 0
    bad = 0

    for ch in sample:
        code = ord(ch)
        if ch in _COMMON_CJK_CHARS:
            good += 3
        elif 0x4E00 <= code <= 0x9FFF:
            good += 1
        elif ch in "\n\r\t " or 0x20 <= code <= 0x7E:
            good += 1
        elif 0x3000 <= code <= 0x303F or 0xFF00 <= code <= 0xFFEF:
            good += 2
        elif code < 0x20 or ch == "\ufffd":
            bad += 10
        else:
            # Rare CJK Extension / obscure symbols often indicate wrong GBK<->Big5 decoding
            bad += 2

    return (good - bad) / max(total, 1)


def decode_bytes_with_detection(raw: bytes) -> tuple[str, str]:
    """Decode raw bytes into (text, encoding_name).

    Supports UTF-8 (with or without BOM), UTF-16, GB18030/GBK, and Big5.
    """
    if not raw:
        return "", "utf-8"

    # 1. Explicit BOM checks
    if raw.startswith(codecs.BOM_UTF8):
        return raw.decode("utf-8-sig"), "utf-8-sig"
    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return raw.decode("utf-16"), "utf-16"

    # 2. Strict UTF-8 check (most modern files; UTF-8 byte patterns are very strict)
    try:
        return raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        pass

    # 3. Try GBK/GB18030 and Big5/Big5-HKSCS and score cleanly decoded candidates
    candidates: list[tuple[float, str, str]] = []
    for enc_label, codec_name in (
        ("gb18030", "gb18030"),
        ("gbk", "gbk"),
        ("big5", "big5hkscs"),
        ("big5", "big5"),
    ):
        try:
            decoded = raw.decode(codec_name)
            score = _score_decoded_text(decoded)
            candidates.append((score, enc_label, decoded))
        except UnicodeDecodeError:
            continue

    if candidates:
        candidates.sort(key=lambda item: item[0], reverse=True)
        best_score, best_label, best_text = candidates[0]
        # Prefer explicit gbk label over gb18030 if gbk also decoded identically
        if best_label == "gb18030":
            for score, label, text in candidates:
                if label == "gbk" and score >= best_score - 1e-6:
                    return text, "gbk"
        return best_text, best_label

    # 4. Fallback via charset_normalizer if installed
    try:
        from charset_normalizer import from_bytes

        best_match = from_bytes(raw).best()
        if best_match is not None:
            enc_name = best_match.encoding or "unknown"
            return str(best_match), enc_name
    except Exception as exc:  # pragma: no cover - defensive fallback
        logger.debug("charset_normalizer fallback failed: %s", exc)

    # 5. Final graceful fallback with replacement characters
    try:
        return raw.decode("gb18030", errors="replace"), "gb18030 (replace)"
    except Exception as exc:
        raise EncodingDetectionError(f"無法辨識檔案編碼：{exc}") from exc


def read_text_with_encoding(file_path: Path) -> tuple[str, str]:
    """Read a text file from disk using automatic encoding detection.

    The original file is opened strictly in read-only binary mode and never modified.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"找不到檔案：{path}")
    if not path.is_file():
        raise ValueError(f"指定路徑不是有效檔案：{path}")

    try:
        raw = path.read_bytes()
    except OSError as exc:
        logger.error("讀取檔案失敗 %s: %s", path, exc)
        raise OSError(f"無法讀取檔案「{path.name}」：{exc}") from exc

    text, encoding = decode_bytes_with_detection(raw)
    # Normalize line endings to \n in memory
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    logger.info("已讀取檔案 %s（偵測編碼：%s）", path.name, encoding)
    return text, encoding
