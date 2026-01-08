"""Tests for the Adreno decode-coverage script and opcode table."""

import csv
import os
import struct
import sys

import pytest

TEST_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(TEST_DIR)
SCRIPTS_DIR = os.path.join(PROJECT_DIR, "scripts")
DOCS_DIR = os.path.join(PROJECT_DIR, "docs")

sys.path.insert(0, SCRIPTS_DIR)
from decode_coverage import (  # noqa: E402
    analyze_file,
    classify,
    decode_word,
    load_opcode_table,
    walk_words,
)


class TestOpcodeTable:
    def test_table_loads(self):
        path = os.path.join(DOCS_DIR, "opcodes.csv")
        table = load_opcode_table(path)
        assert len(table) > 0, "opcode table should not be empty"

    def test_cat0_mnemonics_present(self):
        path = os.path.join(DOCS_DIR, "opcodes.csv")
        table = load_opcode_table(path)
        # Spot-check: every cat0 mnemonic from M1 is in the table.
        expected = {
            "nop": (0, 0, 0b0000, None),
            "br": (0, 0, 0b0001, 0b000),
            "jump": (0, 0, 0b0010, None),
            "call": (0, 0, 0b0011, None),
            "ret": (0, 0, 0b0100, None),
            "kill": (0, 0, 0b0101, None),
            "end": (0, 0, 0b0110, None),
            "predt": (0, 1, 0b1101, None),
            "predf": (0, 1, 0b1110, None),
            "prede": (0, 1, 0b1111, None),
            "getlast": (0, 1, 0b0100, None),
        }
        for mnem, key in expected.items():
            assert table.get(key) == mnem, (
                f"opcodes.csv should map {key} -> {mnem}, got {table.get(key)}"
            )

    def test_csv_has_expected_row_count(self):
        """opcodes.csv should have one row per cat0 mnemonic + branch variants."""
        path = os.path.join(DOCS_DIR, "opcodes.csv")
        with open(path, newline="") as f:
            rows = list(csv.DictReader(f))
        # M1 = 20 mnemonics, but `br` has 7 brtype variants -> 26 rows.
        assert len(rows) >= 25, f"expected >= 25 rows, got {len(rows)}"

    def test_nonexistent_csv_returns_empty(self):
        assert load_opcode_table("/nonexistent/path.csv") == {}


class TestDecodeWord:
    @pytest.fixture
    def words(self, synthetic_cat0_words):
        return synthetic_cat0_words

    def test_nop_decodes(self, words):
        info = decode_word(words["nop"])
        assert info["cat"] == 0
        assert info["group"] == 0
        assert info["opc_lo"] == 0b0000

    def test_end_decodes(self, words):
        info = decode_word(words["end"])
        assert info["cat"] == 0
        assert info["opc_lo"] == 0b0110

    def test_br_brtype(self, words):
        info = decode_word(words["br"])
        assert info["cat"] == 0
        assert info["opc_lo"] == 0b0001
        assert info["brtype"] == 0b000

    def test_ball_brtype(self, words):
        info = decode_word(words["ball"])
        assert info["brtype"] == 0b101

    def test_predt_group1(self, words):
        info = decode_word(words["predt"])
        assert info["group"] == 1
        assert info["opc_lo"] == 0b1101


class TestClassify:
    @pytest.fixture
    def table(self):
        return load_opcode_table(os.path.join(DOCS_DIR, "opcodes.csv"))

    def test_classify_every_cat0_mnemonic(self, synthetic_cat0_words, table):
        for name, word in synthetic_cat0_words.items():
            info = decode_word(word)
            mnem = classify(info, table)
            assert mnem == name, (
                f"classify({name}=0x{word:016x}) returned {mnem!r}"
            )


class TestWalkWords:
    def test_walks_one_word(self):
        data = struct.pack("<Q", 0xDEADBEEFCAFEBABE)
        words = list(walk_words(data))
        assert len(words) == 1
        assert words[0] == (0, 0xDEADBEEFCAFEBABE)

    def test_walks_multiple(self):
        data = struct.pack("<QQQ", 1, 2, 3)
        words = list(walk_words(data))
        assert [w[1] for w in words] == [1, 2, 3]

    def test_skips_trailing_partial(self):
        # 12 bytes -> only 1 complete word.
        data = b"\x00" * 12
        words = list(walk_words(data))
        assert len(words) == 1


class TestM3OpcodeCsvRows:
    """M3 added cat3 ternary ALU + cat4 SFU constructors, plus extracted
    cmps/cmpv from the cat2 fallback. Verify rows landed in opcodes.csv."""

    @pytest.fixture
    def rows(self):
        path = os.path.join(DOCS_DIR, "opcodes.csv")
        with open(path, newline="") as f:
            return list(csv.DictReader(f))

    def test_cat3_mad_family_present(self, rows):
        cat3_mnemonics = {r["mnemonic"] for r in rows if r["category"] == "cat3"}
        for m in ("mad.u16", "mad.s16", "mad.u24", "mad.s24",
                  "mad.f16", "mad.f32", "madsh.u16", "madsh.m16"):
            assert m in cat3_mnemonics, f"cat3 row missing for {m}"

    def test_cat3_sel_family_present(self, rows):
        cat3_mnemonics = {r["mnemonic"] for r in rows if r["category"] == "cat3"}
        for m in ("sel.b16", "sel.b32", "sel.s16", "sel.s32",
                  "sel.f16", "sel.f32"):
            assert m in cat3_mnemonics, f"cat3 row missing for {m}"

    def test_cat3_shx_family_present(self, rows):
        cat3_mnemonics = {r["mnemonic"] for r in rows if r["category"] == "cat3"}
        for m in ("shrm", "shlm", "shrg", "shlg", "andg"):
            assert m in cat3_mnemonics, f"cat3 row missing for {m}"

    def test_cat4_sfu_family_present(self, rows):
        cat4_mnemonics = {r["mnemonic"] for r in rows if r["category"] == "cat4"}
        for m in ("rcp", "rsq", "log2", "exp2", "sin", "cos", "sqrt",
                  "hrsq", "hlog2", "hexp2"):
            assert m in cat4_mnemonics, f"cat4 row missing for {m}"

    def test_cat2_cmp_extraction_present(self, rows):
        cat2_mnemonics = {r["mnemonic"] for r in rows if r["category"] == "cat2"}
        for m in ("cmps.f", "cmpv.f", "cmps.u", "cmps.s",
                  "cmpv.u", "cmpv.s"):
            assert m in cat2_mnemonics, f"cat2 cmp row missing for {m}"


class TestM3DecodeBytePatterns:
    """Synthetic 64-bit ir3 words for representative M3 mnemonics.
    These exercise the cat/opc bit-field decoding pipeline."""

    @staticmethod
    def build_cat3(opc, al_op=0, dst=0, src1=0, src2=0, src3=0):
        word = 0
        word |= 0b011 << 61               # cat3
        word |= (opc & 0xF) << 55         # c3_opc [55:58]
        word |= (al_op & 0x1) << 13       # c3_al_op
        word |= (dst & 0xFF) << 32
        word |= (src1 & 0x1FFF)           # SRC1 [0:12]
        word |= (src2 & 0xFF) << 47       # SRC2 [47:54]
        word |= (src3 & 0x1FFF) << 16     # SRC3 [16:28]
        return word

    @staticmethod
    def build_cat4(opc, dst=0, src=0):
        word = 0
        word |= 0b100 << 61               # cat4
        word |= (opc & 0x3F) << 53        # c4_opc [53:58]
        word |= (dst & 0xFF) << 32
        word |= (src & 0xFFFF)            # SRC [0:15]
        return word

    def test_mad_f32_layout(self):
        word = self.build_cat3(opc=0b0111, al_op=0, dst=1, src1=2,
                                src2=3, src3=4)
        info = decode_word(word)
        assert info["cat"] == 3

    def test_sel_b32_layout(self):
        word = self.build_cat3(opc=0b1001, al_op=0)
        info = decode_word(word)
        assert info["cat"] == 3

    def test_shrm_alt_op_layout(self):
        # AL OP=1, OPC=1000 -> shrm.
        word = self.build_cat3(opc=0b1000, al_op=1)
        info = decode_word(word)
        assert info["cat"] == 3

    def test_rcp_layout(self):
        word = self.build_cat4(opc=0b000000, dst=5, src=6)
        info = decode_word(word)
        assert info["cat"] == 4

    def test_sin_layout(self):
        word = self.build_cat4(opc=0b000100)
        info = decode_word(word)
        assert info["cat"] == 4

    def test_hrsq_layout(self):
        word = self.build_cat4(opc=0b001001)
        info = decode_word(word)
        assert info["cat"] == 4


class TestAnalyzeFile:
    @pytest.fixture
    def table(self):
        return load_opcode_table(os.path.join(DOCS_DIR, "opcodes.csv"))

    def test_synthetic_binary_full_coverage(self, synthetic_cat0_binary, table):
        result = analyze_file(str(synthetic_cat0_binary), table)
        assert result is not None
        name, total, decoded_count, unknown = result
        assert total > 0
        # Every M1 cat0 mnemonic should be in the table.
        assert decoded_count == total, (
            f"expected full coverage of synthetic cat0 binary, "
            f"got {decoded_count}/{total}, unknown={unknown}"
        )

    def test_nonexistent_returns_none(self, table):
        assert analyze_file("/nonexistent/path.bin", table) is None
