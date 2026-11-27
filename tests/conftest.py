"""Pytest fixtures for the Adreno Ghidra extension tests."""

import os
import struct
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
_GHIDRA_ENV = os.environ.get("GHIDRA_INSTALL_DIR")
GHIDRA_INSTALL_DIR = Path(_GHIDRA_ENV) if _GHIDRA_ENV else None


@pytest.fixture(scope="session")
def ghidra_install_dir():
    """Path to the local Ghidra install (GHIDRA_INSTALL_DIR). Skips tests when unset or absent."""
    if GHIDRA_INSTALL_DIR is None:
        pytest.skip("GHIDRA_INSTALL_DIR is not set")
    if not (GHIDRA_INSTALL_DIR / "support" / "sleigh").exists():
        pytest.skip(f"Ghidra not at {GHIDRA_INSTALL_DIR}")
    return GHIDRA_INSTALL_DIR


@pytest.fixture(scope="session")
def sleigh_languages_dir():
    """Path to data/languages/ inside the repo."""
    return REPO_ROOT / "data" / "languages"


@pytest.fixture(scope="session")
def repo_root():
    return REPO_ROOT


@pytest.fixture
def synthetic_cat0_words():
    """Hand-rolled cat0 instruction words for unit tests.

    Returns dict[mnemonic] -> 64-bit word built from the cat / opc_hi /
    opc_lo / brtype fields documented in docs/ENCODING.md.
    """

    def build(cat, group, opc_lo, brtype=0):
        word = 0
        word |= (cat & 0x7) << 61
        word |= (group & 0x1) << 51
        word |= (opc_lo & 0xF) << 55
        word |= (brtype & 0x7) << 37
        return word

    return {
        "nop": build(0, 0, 0b0000),
        "br": build(0, 0, 0b0001, 0b000),
        "bany": build(0, 0, 0b0001, 0b100),
        "ball": build(0, 0, 0b0001, 0b101),
        "brao": build(0, 0, 0b0001, 0b001),
        "braa": build(0, 0, 0b0001, 0b010),
        "brac": build(0, 0, 0b0001, 0b011),
        "brax": build(0, 0, 0b0001, 0b110),
        "jump": build(0, 0, 0b0010),
        "call": build(0, 0, 0b0011),
        "ret": build(0, 0, 0b0100),
        "kill": build(0, 0, 0b0101),
        "end": build(0, 0, 0b0110),
        "emit": build(0, 0, 0b0111),
        "cut": build(0, 0, 0b1000),
        "chmask": build(0, 0, 0b1001),
        "chsh": build(0, 0, 0b1010),
        "flow_rev": build(0, 0, 0b1011),
        "bkt": build(0, 1, 0b0000),
        "getlast": build(0, 1, 0b0100),
        "getone": build(0, 1, 0b0101),
        "shps": build(0, 1, 0b0111),
        "shpe": build(0, 1, 0b1000),
        "predt": build(0, 1, 0b1101),
        "predf": build(0, 1, 0b1110),
        "prede": build(0, 1, 0b1111),
    }


@pytest.fixture
def synthetic_cat0_binary(tmp_path, synthetic_cat0_words):
    """A raw .bin file containing every cat0 mnemonic, one word each."""
    path = tmp_path / "cat0_all.bin"
    with open(path, "wb") as f:
        for _name, word in synthetic_cat0_words.items():
            f.write(struct.pack("<Q", word))
    return path
