"""Tests for the HS v3 Stage 1 reference validator (protocol draft 0.4 + exact-registry patch, unapproved).

NDS excerpts used here are VALIDATOR TEST VECTORS, not Stage 1 experimental fixtures.
Run:  python3 -I -m unittest discover -s tests -v   (from the hs3 directory)
"""
import hashlib, os, re, sys, unittest
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "validator"))
sys.path.insert(0, ROOT)
import run_pilot as pilot  # noqa: E402
import hs3_stage1_validator as v  # noqa: E402

NDS_PATH = os.path.join(ROOT, "data", "nds_canonical_text.txt")
NDS_SHA = "42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb"
NDS = open(NDS_PATH, encoding="utf-8").read()
LM = 5000   # test-only L_max; NOT a protocol value


def val(text, quote, l_max=LM, start=0, chunk="c0"):
    return v.validate_occurrence(chunk, text, start, quote, l_max)


class T00_G4Accounting(unittest.TestCase):
    def test_g4_union_counts_overlapping_failures_once(self):
        rows = [
            SimpleNamespace(failures=["ambiguous", "over_length"], non_contiguous=True),
            SimpleNamespace(failures=["unsupported"], non_contiguous=False),
            SimpleNamespace(failures=["over_length"], non_contiguous=False),
        ]
        self.assertEqual(pilot.g4_rate(rows), 2 / 3)
        self.assertEqual(sum(1 for row in rows if pilot.g4_failed(row)), 2)


class T00_Provenance(unittest.TestCase):
    def test_nds_text_hash(self):
        self.assertEqual(hashlib.sha256(open(NDS_PATH, "rb").read()).hexdigest(), NDS_SHA)
        self.assertEqual(len(NDS), 63020)

    def test_fold_is_one_to_one(self):
        s = "a‘b’c“d”e–f—g"
        self.assertEqual(len(v.fold(s)), len(s))
        self.assertEqual(v.fold(s), "a'b'c\"d\"e-f-g")


class T01_Whitespace(unittest.TestCase):          # cases 1-3
    def test_ordinary_flexibility(self):
        r = val("one two   three", "one two three")
        self.assertTrue(r.valid); self.assertEqual(r.cls, "whitespace_only")
        self.assertEqual((r.start, r.end), (0, 15))

    def test_linebreaks_tabs_repeated(self):
        r = val("x The department will\n\t  resource counterterrorism. y", "The department will resource counterterrorism.")
        self.assertTrue(r.valid); self.assertEqual(r.cls, "whitespace_only")
        self.assertEqual(r.start, 2)

    def test_leading_trailing_whitespace_in_quote(self):
        r = val("abc def ghi", "  def  ")
        self.assertTrue(r.valid); self.assertEqual(r.cls, "exact"); self.assertEqual(("def" , r.start, r.end), ("def", 4, 7))

    def test_exact_includes_same_whitespace(self):
        r = val("abc  def", "abc  def")
        self.assertEqual(r.cls, "exact")

    def test_quote_must_have_whitespace_where_source_has(self):
        self.assertFalse(val("abc def", "abcdef").valid)          # no whitespace invention


class T02_BoundaryPunctuation(unittest.TestCase):  # case 4
    def test_trailing_period(self):
        t = "It ends here. Next sentence."
        self.assertTrue(val(t, "It ends here.").valid)
        self.assertTrue(val(t, "It ends here").valid)              # substring is still contiguous
        self.assertEqual(val(t, "It ends here.").end, 13)

    def test_not_whole_sentence_is_still_contiguous(self):
        self.assertTrue(val("a, b; c: d", "b; c").valid)


def nds_hyphen_breaks():
    """The seven real line-ending hyphens in the canonical NDS text."""
    return [m for m in re.finditer(r"([A-Za-z]+)-[ \t]*\n[ \t]*([A-Za-z]+)", NDS)]


class T03_RealHyphens(unittest.TestCase):          # cases 5-6
    @staticmethod
    def contexts():
        """Seven real breaks with ~30 chars of context each side so each quote is unique."""
        out = []
        for m in nds_hyphen_breaks():
            s, e = max(0, m.start() - 30), min(len(NDS), m.end() + 30)
            out.append((m, NDS[s:e]))
        return out

    def test_there_are_seven(self):
        lines = [l for l in NDS.split("\n") if l.rstrip().endswith("-")]
        self.assertEqual(len(lines), 7)
        self.assertEqual(len(nds_hyphen_breaks()), 7)

    def test_each_real_break_exact_original_whitespace(self):
        for m, ctx in self.contexts():
            q = ctx.strip()
            r = val(NDS, q)
            self.assertTrue(r.valid, q)
            self.assertEqual(r.cls, "exact", q)

    def test_each_real_break_literal_hyphen_retained(self):
        for m, ctx in self.contexts():
            q = re.sub(r"-[ \t]*\n[ \t]*", "-", ctx.strip())
            q = re.sub(r"\s+", " ", q)
            r = val(NDS, q)
            self.assertTrue(r.valid, q)
            self.assertEqual(r.cls, "whitespace_only", q)

    def test_each_real_break_no_dehyphenation(self):
        for m, ctx in self.contexts():
            q = re.sub(r"-[ \t]*\n[ \t]*", "", ctx.strip())
            q = re.sub(r"\s+", " ", q)
            r = val(NDS, q)
            self.assertFalse(r.valid, q)
            self.assertEqual(r.failures, ["unsupported"], q)

    def test_each_real_break_hyphen_to_space_rejected(self):
        for m, ctx in self.contexts():
            q = re.sub(r"-[ \t]*\n[ \t]*", " ", ctx.strip())
            self.assertFalse(val(NDS, q).valid, q)

    def test_bare_compound_is_ambiguous_not_wrong(self):
        r = val(NDS, "narco-terrorists")
        self.assertIn("ambiguous", r.failures)

    def test_inline_hyphen_must_stay(self):
        self.assertFalse(val("abc xx-yy def", "xxyy").valid)
        self.assertEqual(val("abc xx-yy def", "xx-yy").cls, "exact")


class T04_CurlyQuotes(unittest.TestCase):          # case 7
    def test_real_curly_apostrophe(self):
        i = NDS.index("Strategy’s")
        ctx = NDS[i:i + 40]
        exact = val(NDS, ctx.split("\n")[0][:20])
        self.assertTrue(exact.valid); self.assertEqual(exact.cls, "exact")
        straight = val(NDS, ctx.split("\n")[0][:20].replace("’", "'"))
        self.assertTrue(straight.valid); self.assertEqual(straight.cls, "punctuation_fold")
        self.assertEqual((straight.start, straight.end), (exact.start, exact.end))

    def test_double_curly(self):
        t = "He said “hello there” to them."
        self.assertEqual(val(t, "“hello there”").cls, "exact")
        self.assertEqual(val(t, '"hello there"').cls, "punctuation_fold")
        self.assertEqual(val(t, "“hello there”").start, 8)


class T05_Dashes(unittest.TestCase):               # case 8
    def test_real_em_dash(self):
        q = "substantially more powerful than Russia—it is not even"
        self.assertIn("substantially more powerful than Russia—it", NDS)
        self.assertEqual(val(NDS, q).cls, "exact")
        r = val(NDS, q.replace("—", "-"))
        self.assertTrue(r.valid); self.assertEqual(r.cls, "punctuation_fold")

    def test_en_dash_folds(self):
        self.assertEqual(val("ages 5–10 only", "5-10").cls, "punctuation_fold")

    def test_em_dash_equals_hyphen_both_directions(self):
        self.assertTrue(val("a - b", "a — b").valid)


class T06_UnsupportedSubstitutions(unittest.TestCase):  # case 9
    def test_not_in_table(self):
        t = "Strategy’s plan"
        for sub in ("`", "´", "ʼ", "′"):
            r = val(t, "Strategy" + sub + "s plan")
            self.assertFalse(r.valid, sub)
            self.assertEqual(r.failures, ["unsupported"])

    def test_no_punctuation_deletion(self):
        self.assertFalse(val("so, then", "so then").valid)
        self.assertFalse(val("it's", "its").valid)

    def test_ellipsis_char_not_equivalent_to_dots(self):
        self.assertFalse(val("wait...", "wait…").valid)


class T07_SplicesAndMarkers(unittest.TestCase):    # case 10
    A = "The first sentence ends here. Middle filler text sits here. The second sentence starts now."

    def test_joined_passages_unsupported_and_labelled(self):
        r = val(self.A, "The first sentence ends here ... The second sentence starts now.")
        self.assertEqual(r.failures, ["unsupported"]); self.assertTrue(r.probable_splice)

    def test_joined_without_marker_not_labelled(self):
        r = val(self.A, "The first sentence ends here. The second sentence starts now.")
        self.assertEqual(r.failures, ["unsupported"]); self.assertFalse(r.probable_splice)

    def test_marker_present_in_source_is_just_text(self):
        t = "Contents ........ 5 and more"
        r = val(t, "Contents ........ 5")
        self.assertTrue(r.valid)                       # markers play no part in validity
        self.assertFalse(r.probable_splice)

    def test_nds_has_toc_dot_leaders_only(self):
        self.assertEqual(NDS.count("…"), 0)
        self.assertEqual(NDS.count("["), 0)


class T08_Ambiguity(unittest.TestCase):            # case 11
    def test_repeated_phrase(self):
        r = val("alpha beta. alpha beta.", "alpha beta")
        self.assertEqual(r.failures, ["ambiguous"]); self.assertEqual(r.match_count, 2)

    def test_real_nds_ambiguous(self):
        r = val(NDS, "the United States")
        self.assertIn("ambiguous", r.failures)

    def test_ambiguity_created_by_folding(self):
        t = "it’s here. it's here."
        r = val(t, "it's here.")
        self.assertEqual(r.failures, ["ambiguous"])
        # DOCUMENTED DISAGREEMENT (see DISAGREEMENTS.md #1): the EXACT curly quote is also
        # ambiguous under the written sequence, although it matches one location exactly.
        r2 = val(t, "it’s here.")
        self.assertEqual(r2.failures, ["ambiguous"])


class T09_Length(unittest.TestCase):               # case 12
    def test_over_length(self):
        r = val("x " * 50, "x " * 40, l_max=10)
        self.assertIn("over_length", r.failures)

    def test_ambiguous_and_over_length_both_reported(self):
        r = val("aaa aaa bbb. aaa aaa bbb.", "aaa aaa bbb", l_max=5)
        self.assertEqual(sorted(r.failures), ["ambiguous", "over_length"])

    def test_length_after_collapse_and_trim(self):
        q = "  ab   cd  "
        self.assertEqual(val("ab cd", q, l_max=5).failures, [])
        self.assertEqual(val("ab cd", q, l_max=4).failures, ["over_length"])

    def test_length_counts_code_points(self):
        t = "\U0001D49C" * 3                     # astral chars: 3 code points, 6 UTF-16 units, 12 bytes
        self.assertEqual(val(t, t, l_max=3).failures, [])
        self.assertEqual(val(t, t, l_max=2).failures, ["over_length"])

    def test_fixture_feasibility(self):
        self.assertTrue(v.fixture_feasible("a  b", 3))
        self.assertFalse(v.fixture_feasible("a  b", 2))


class T10_Offsets(unittest.TestCase):              # case 13
    def test_offsets_are_code_points_original_text(self):
        t = "\U0001D49C’ pre. Target—text here. post"
        r = val(t, "Target-text here.")
        self.assertTrue(r.valid)
        self.assertEqual(t[r.start:r.end], "Target—text here.")
        self.assertEqual(r.start, t.index("Target"))

    def test_offsets_with_chunk_start(self):
        t = "0123456789 hello world"
        r = v.validate_occurrence("c1", t[5:], 5, "hello  world", LM)
        self.assertEqual(t[r.start:r.end], "hello world")

    def test_offsets_under_every_equivalence_on_nds(self):
        samples = []
        for q in ("Strategy’s", "Russia—it", "narco-\nterrorists", "self-\ncongratulatory"):
            samples.append(q)
        for q in samples:
            r = val(NDS, q)
            if r.valid:
                self.assertEqual(NDS[r.start:r.end], q)
            for alt in (q.replace("’", "'").replace("—", "-").replace("\n", " "),):
                r2 = val(NDS, alt)
                if r.valid and r2.valid:
                    self.assertEqual((r.start, r.end), (r2.start, r2.end))


class T11_HyphenProvenance(unittest.TestCase):
    def test_literal_hyphen_absorbs_newline(self):
        self.assertTrue(val("a-\nb", "a-b").valid)

    def test_em_dash_does_not_absorb_newline(self):
        r = val("a—\nb", "a-b");   self.assertEqual(r.failures, ["unsupported"])
        r = val("a—\nb", "a—b"); self.assertEqual(r.failures, ["unsupported"])

    def test_en_dash_does_not_absorb_newline(self):
        self.assertFalse(val("1–\n2", "1-2").valid)

    def test_em_dash_with_quote_whitespace_ok(self):
        self.assertTrue(val("a—\nb", "a— b").valid)      # whitespace given in quote

    def test_whitespace_after_hyphen_in_source_with_spaces(self):
        self.assertTrue(val("well- known", "well-known").valid)


class T12_Accounting(unittest.TestCase):
    TEXT_A = "alpha one. The shared quote here. omega"
    TEXT_B = "unrelated chunk text only"

    def test_valid_in_one_chunk_invalid_in_other(self):
        q = "The shared quote here."
        ra = val(self.TEXT_A, q, chunk="A"); rb = val(self.TEXT_B, q, chunk="B")
        acc = v.accounting([ra, rb])
        self.assertEqual(acc["raw_outputs"], 2)
        self.assertEqual(acc["unique_normalized_quotations"], 1)
        self.assertEqual(acc["valid_unique_quotations"], 1)
        self.assertEqual(acc["raw_validity_rate"], 0.5)
        self.assertEqual(acc["unique_validity_rate"], 1.0)
        detail = acc["unique_detail"][v.normalized_quote_text(q)]
        self.assertIn(("B", False, ("unsupported",)), detail)    # invalid occurrence still visible

    def test_identity_uses_whitespace_and_fold(self):
        a = val("it's x", "it's  x"); b = val("it’s x", "it’s x")
        self.assertEqual(v.accounting([a, b])["unique_normalized_quotations"], 1)

    def test_identity_does_not_remove_punctuation(self):
        a = val("so, then", "so, then"); b = val("so then", "so then")
        self.assertEqual(v.accounting([a, b])["unique_normalized_quotations"], 2)


class T13_RecoveryAndOverlap(unittest.TestCase):
    def setUp(self):
        # synthetic 3-chunk layout with 1,280-char overlap (cap 16,000)
        self.fx = ("filler sentence number. " * 2000)
        self.plant = "The department will review its counterterrorism approach annually."
        pos = 14720 + 300                                    # inside overlap of chunk0/chunk1
        self.fx = self.fx[:pos] + self.plant + " " + self.fx[pos:]
        self.chunks = {"c0": (0, 16000), "c1": (14720, 30720)}
        self.span = v.locate_unique(self.fx, self.plant)

    def occ(self, cid, quote):
        s, e = self.chunks[cid]
        return v.validate_occurrence(cid, self.fx[s:e], s, quote, LM)

    def test_unique_location(self):
        self.assertEqual(self.fx[self.span[0]:self.span[1]], self.plant)

    def test_plant_not_unique_raises(self):
        with self.assertRaises(ValueError):
            v.locate_unique("dup dup", "dup")

    def test_overlap_recovered_by_either_chunk(self):
        for cid in ("c0", "c1"):
            self.assertTrue(v.plant_recovered(self.span, self.chunks, [self.occ(cid, self.plant)]), cid)

    def test_two_valid_occurrences_count_once(self):
        res = [self.occ("c0", self.plant), self.occ("c1", self.plant), self.occ("c0", "The department will review its")]
        self.assertTrue(v.plant_recovered(self.span, self.chunks, res))     # boolean: numerator cannot exceed 1

    def test_partial_cover_does_not_recover(self):
        r = self.occ("c0", "The department will review its")
        self.assertTrue(r.valid)
        self.assertFalse(v.plant_recovered(self.span, self.chunks, [r]))

    def test_quote_returned_for_chunk_without_plant(self):
        s, e = (0, 16000)
        r = v.validate_occurrence("c2", "no plant here at all", 40000, self.plant, LM)
        self.assertFalse(r.valid)
        self.chunks["c2"] = (40000, 56000)
        self.assertFalse(v.plant_recovered(self.span, self.chunks, [r]))

    def test_coverage_union_counts_overlaps_once(self):
        a = self.occ("c0", self.plant); b = self.occ("c0", "department will review its counterterrorism")
        frac = v.coverage_fraction(self.chunks["c0"], [a, b], "c0")
        self.assertAlmostEqual(frac, len(self.plant) / 16000)



class T14_IgnorableCodePoints(unittest.TestCase):    # Draft 0.4 amendment; synthetic vectors only
    BEL, BS, ZW = "\x07", "\x08", "\u200b"

    def test_bel_after_tab_tab_paragraph_number(self):
        src = "Intro.\n1.\t\t" + self.BEL + "The Government will act.\n"
        r = val(src, "1. The Government will act.")
        self.assertTrue(r.valid, r.failures)
        self.assertEqual(r.cls, "ignorable_code_point")
        self.assertEqual(src[r.start:r.end], "1.\t\t" + self.BEL + "The Government will act.")   # BEL covered

    def test_quote_starting_after_bel_excludes_bel(self):
        src = "1.\t\t" + self.BEL + "The Government will act."
        r = val(src, "The Government will act.")
        self.assertTrue(r.valid)
        self.assertEqual(src[r.start:r.end], "The Government will act.")
        self.assertEqual(r.cls, "exact")                 # nothing skipped inside the span

    def test_zero_width_space_inside_word(self):
        src = "the Strategic" + self.ZW + "Framework applies"
        r = val(src, "the StrategicFramework applies")
        self.assertTrue(r.valid)
        self.assertEqual(r.cls, "ignorable_code_point")
        self.assertEqual(src[r.start:r.end], src)

    def test_ignorable_does_not_license_missing_whitespace(self):
        src = "alpha " + self.BEL + "beta"                 # whitespace is present in the source
        self.assertTrue(val(src, "alpha beta").valid)
        self.assertFalse(val("alpha" + self.BEL + "beta", "alpha beta").valid)   # no whitespace in source
        self.assertFalse(val("alpha beta", "alphabeta").valid)

    def test_ignorable_at_quote_boundary_is_dropped_from_quote(self):
        src = "alpha beta gamma"
        for q in (self.BEL + "beta gamma", "beta gamma" + self.ZW, self.BS + "beta" + self.BEL + " gamma"):
            r = val(src, q)
            self.assertTrue(r.valid, repr(q))
            self.assertEqual(src[r.start:r.end], "beta gamma")
        self.assertFalse(val(src, self.BEL + self.ZW).valid)      # empty after dropping -> unsupported

    def test_ignorable_in_source_at_match_edges_not_absorbed(self):
        src = self.BEL + "beta gamma" + self.ZW
        r = val(src, "beta gamma")
        self.assertEqual((r.start, r.end), (1, 11))
        self.assertEqual(r.cls, "exact")

    def test_ambiguity_introduced_by_ignorable(self):
        src = "x ab y a" + self.BEL + "b y"
        r = val(src, "ab y")
        self.assertIn("ambiguous", r.failures)
        self.assertEqual(r.match_count, 2)
        # without the ignorable the quote is unique
        self.assertTrue(val("x ab y a b y", "ab y").valid)

    def test_hyphen_rule_unchanged_and_ignorable_after_hyphen(self):
        src = "a long-\n     term plan"
        self.assertEqual(val(src, "a long-term plan").cls, "whitespace_only")
        self.assertFalse(val(src, "a longterm plan").valid)           # no dehyphenation
        src2 = "a long-" + self.BEL + "\n term plan"
        r = val(src2, "a long-term plan")
        self.assertTrue(r.valid)
        self.assertEqual(r.cls, "ignorable_code_point")
        # provenance: dash that is not a literal hyphen still rejects whitespace after it
        self.assertFalse(val("a long\u2013\n term", "a long-term").valid)

    def test_identity_and_length_use_dropped_quote(self):
        a = val("foo bar", "foo" + self.BEL + " bar", l_max=7)
        b = val("foo bar", "foo bar", l_max=7)
        self.assertEqual(a.normalized, b.normalized)
        self.assertEqual(a.norm_len, 7)
        self.assertEqual(a.failures, [])

    def test_whitespace_controls_stay_whitespace(self):
        for ch in ("\r", "\x0b", "\x0c", "\x85"):
            self.assertFalse(v.is_ignorable(ch), repr(ch))
        # exact-allowlist patch: whitespace controls (\r \x0b \x0c \x85) ARE registered whitespace
        for ch in ("\r", "\x0b", "\x0c", "\x85"):
            self.assertTrue(v.is_ws(ch), repr(ch))
        for ch in ("\x07", "\x08", "\u200b"):
            self.assertTrue(v.is_ignorable(ch), repr(ch))
        # soft hyphen and BOM are NOT ignorable under the exact registry (changed from category-based draft 0.4)
        for ch in ("\u00ad", "\ufeff"):
            self.assertFalse(v.is_ignorable(ch), repr(ch))
        self.assertFalse(v.is_ignorable("\t") or v.is_ignorable("\n"))

    def test_nds_has_no_ignorables(self):
        self.assertEqual([c for c in NDS if v.is_ignorable(c)], [])


class T15_ExactRegistryPatch(unittest.TestCase):
    """Exact ignorable allowlist, literal 25-point whitespace registry, shared normaliser.
    Synthetic strings only; no IR2023 text."""
    BEL, BS, ZW, SHY, BOM = "\x07", "\x08", "\u200b", "\u00ad", "\ufeff"
    WS25 = [0x9, 0xA, 0xB, 0xC, 0xD, 0x20, 0x85, 0xA0, 0x1680] + list(range(0x2000, 0x200B)) + \
           [0x2028, 0x2029, 0x202F, 0x205F, 0x3000]

    # ---- registries are literal ------------------------------------------------------
    def test_registries_exact(self):
        self.assertEqual(v.IGNORABLE_CODE_POINTS, frozenset({"\u0007", "\u0008", "\u200b"}))
        self.assertEqual(sorted(ord(c) for c in v.WHITESPACE_CODE_POINTS), sorted(self.WS25))
        self.assertEqual(len(v.WHITESPACE_CODE_POINTS), 25)
        self.assertEqual(sorted(v.FOLD_TABLE), [0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D])

    def test_runtime_independent_source(self):
        import ast
        src = open(os.path.join(ROOT, "validator", "hs3_stage1_validator.py"), encoding="utf-8").read()
        tree = ast.parse(src)
        banned_attrs = {"isspace", "strip", "lstrip", "rstrip", "casefold", "lower", "upper",
                        "split", "splitlines", "isalpha", "isalnum", "category", "normalize"}
        for n in ast.walk(tree):
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                names = [a.name for a in n.names] + [getattr(n, "module", "") or ""]
                self.assertNotIn("unicodedata", names)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
                self.assertNotIn(n.func.attr, banned_attrs, ast.dump(n)[:120])
        docs = set()
        for n in ast.walk(tree):
            if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and ast.get_docstring(n, clean=False):
                docs.add(ast.get_docstring(n, clean=False))
        for n in ast.walk(tree):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value not in docs:
                for bad in ("\\s", "\\w", "\\d", "\\b"):
                    self.assertNotIn(bad, n.value)
        flags = [n for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr in ("I", "IGNORECASE", "U", "UNICODE")]
        self.assertEqual(flags, [])

    def test_001c_to_001f_not_whitespace_and_literal(self):
        for cp in range(0x1C, 0x20):
            ch = chr(cp)
            self.assertFalse(v.is_ws(ch)); self.assertFalse(v.is_ignorable(ch))
            self.assertFalse(val("alpha" + ch + "beta", "alpha beta").valid)       # not whitespace
            self.assertTrue(val("alpha" + ch + "beta", "alpha" + ch + "beta").valid)  # literal character
            self.assertEqual(v.collapse("a" + ch + "b"), "a" + ch + "b")

    def test_whitespace_members_match_as_whitespace(self):
        for cp in self.WS25:
            ch = chr(cp)
            r = val("alpha" + ch + "beta", "alpha beta")
            self.assertTrue(r.valid, hex(cp))
            self.assertEqual(v.collapse("a" + ch + ch + "b"), "a b")

    def test_tab_newline_independent_of_ignorables(self):
        for ch in ("\t", "\n"):
            self.assertTrue(v.is_ws(ch)); self.assertFalse(v.is_ignorable(ch))
        self.assertEqual(v.normalise("a\t\n b"), "a b")

    # ---- allowlist positives / negatives ------------------------------------------------
    def test_allowlist_positive_dropped_and_offsets_unchanged(self):
        for ch in (self.BEL, self.BS, self.ZW):
            src = "pre one" + ch + "two post"
            r = val(src, "onetwo", start=1000)
            self.assertTrue(r.valid, repr(ch))
            self.assertEqual(src[r.start - 1000:r.end - 1000], "one" + ch + "two")   # original text span
            self.assertEqual((r.start, r.end), (1000 + 4, 1000 + 4 + 7))
            # quote carrying the ignorable is dropped to the same normalised quotation
            self.assertEqual(v.normalise("one" + ch + "two"), "onetwo")

    def test_negative_soft_hyphen_and_bom_not_dropped_not_skipped(self):
        for ch in (self.SHY, self.BOM):
            self.assertFalse(val("foo" + ch + "bar", "foobar").valid, repr(ch))           # not skipped in source
            self.assertTrue(val("foo" + ch + "bar", "foo" + ch + "bar").valid)             # literal char
            self.assertFalse(val("foobar", "foo" + ch + "bar").valid)                       # not dropped from quote
            self.assertEqual(v.normalise("a" + ch + "b"), "a" + ch + "b")
        self.assertEqual(val("\ufefffoo", "foo").start, 1)                                  # BOM stays a literal char before match

    def test_decoder_bom_is_not_implicitly_transformed(self):
        data = b"\xef\xbb\xbfabc"
        self.assertEqual(data.decode("utf-8")[0], "\ufeff")        # utf-8 (not utf-8-sig): BOM kept literal
        self.assertEqual(len(data.decode("utf-8")), 4)
        self.assertFalse(v.is_ignorable("\ufeff"))

    def test_offsets_survive_every_registry_edge(self):
        src = "a" + self.BEL + " " + self.BS + "b" + self.ZW + "c"
        r = val(src, "a bc")
        self.assertTrue(r.valid)
        self.assertEqual(src[r.start:r.end], src)
        self.assertEqual(r.cls, "ignorable_code_point")

    # ---- one normaliser, four paths ------------------------------------------------------
    def test_ordering_drop_collapse_trim_fold(self):
        self.assertEqual(v.normalise("a " + self.BEL + " b"), "a b")        # drop first -> spaces collapse
        self.assertEqual(v.normalised_length("a " + self.BEL + " b"), 3)
        self.assertEqual(v.normalise(self.BEL + " abc " + self.BS), "abc")  # trim after drop
        self.assertEqual(v.normalise("\u201ca\u201d" + self.ZW + " \u2014 b"), '"a" - b')
        for s in ("a " + self.BEL + " b", "\u201cx\u201d\n\u00a0y", self.BEL + self.BS):
            self.assertEqual(v.normalise(v.normalise(s)), v.normalise(s))      # idempotent

    def test_identity_correct_when_called_directly(self):
        self.assertEqual(v.normalized_quote_text("a" + self.BEL + " b"), "a b")
        self.assertEqual(v.normalized_quote_text("a b"), v.normalized_quote_text("a" + self.BEL + "  b"))
        r = val("a b", "a" + self.BEL + " b")
        self.assertEqual(r.normalized, v.normalized_quote_text("a" + self.BEL + " b"))

    def test_four_paths_agree(self):
        samples = ["x" * 10, "x" * 5 + self.BEL + "y" * 5, " " + "x" * 8 + self.BS + " ",
                   "a " + self.BEL + " b", "\u201cq\u201d" + self.ZW, "p\u00a0\u00a0q", "z" + self.SHY + "z"]
        for s in samples:
            n = v.normalised_length(s)
            self.assertEqual(n, len(v.normalise(s)))
            for l_max in (n - 1, n, n + 1):
                if l_max < 0:
                    continue
                r = v.validate_occurrence("c", s, 0, s, l_max)
                self.assertEqual(r.norm_len, n)
                self.assertEqual("over_length" in r.failures, n > l_max)
                self.assertEqual(v.fixture_feasible(s, l_max), n <= l_max)

    def test_boundary_600_601(self):
        two = "x" * 599 + self.BEL + "y"        # raw 601, normalised 600
        self.assertEqual(len(two), 601)
        self.assertEqual(v.normalised_length(two), 600)
        self.assertTrue(v.fixture_feasible(two, 600))
        self.assertNotIn("over_length", v.validate_occurrence("c", two, 0, two, 600).failures)
        over = "x" * 600 + self.BEL + "y"        # raw 602, normalised 601
        self.assertEqual(v.normalised_length(over), 601)
        self.assertFalse(v.fixture_feasible(over, 600))
        self.assertIn("over_length", v.validate_occurrence("c", over, 0, over, 600).failures)
        # whitespace collapse + ignorable at the ends still lands on the same count
        edge = self.BEL + " " + "x" * 600 + "  " + self.BS
        self.assertEqual(v.normalised_length(edge), 600)
        self.assertTrue(v.fixture_feasible(edge, 600))

    # ---- splice-marker label (reporting only) --------------------------------------------
    def test_splice_label_pinned(self):
        yes = ["a ... b", "a \u2026 b", "[omitted]", "[ omitted ]", "[OMITTED]", "[Omitted]",
               "[\u00a0omitted\u2003]", "[om" + self.BEL + "itted]"]
        no = ["[\x1comitted\x1c]", "[\x1fomitted]", "[om\u0130tted]", "[om\u0131tted]", "[omitted", "omitted]",
              "[om\u00adited]", "plain text"]
        for q in yes:
            self.assertTrue(v.probable_splice_label(q), repr(q))
        for q in no:
            self.assertFalse(v.probable_splice_label(q), repr(q))

    def test_splice_label_never_changes_validity(self):
        src = "alpha beta gamma"
        for q in ("alpha ... gamma", "alpha gamma", "[omitted] gamma"):
            r = val(src, q)
            self.assertFalse(r.valid)
            self.assertEqual(r.failures, ["unsupported"])
        self.assertTrue(val(src, "alpha beta").valid)
        self.assertFalse(val(src, "alpha beta").probable_splice)        # only set on unsupported quotes

    def test_unmarked_ordered_fragments_are_non_contiguous(self):
        r = val("alpha beta gamma", "alpha gamma")
        self.assertFalse(r.valid)
        self.assertEqual(r.failures, ["unsupported"])
        self.assertTrue(r.non_contiguous)

    def test_whitespace_free_join_of_ordered_fragments_is_non_contiguous(self):
        r = val("alpha middle gamma", "alphagamma")
        self.assertFalse(r.valid)
        self.assertTrue(r.non_contiguous)

    def test_unrelated_unsupported_quote_is_not_non_contiguous(self):
        r = val("alpha beta gamma", "completely absent")
        self.assertFalse(r.valid)
        self.assertFalse(r.non_contiguous)

    def test_three_ordered_fragments_with_two_omissions(self):
        r = val("alpha inserted beta inserted gamma", "alpha beta gamma")
        self.assertFalse(r.valid)
        self.assertTrue(r.non_contiguous)

    # ---- regression against the pre-patch (category-based) validator ----------------------
    def test_regression_differential_on_nds(self):
        import importlib.util, random
        spec = importlib.util.spec_from_file_location("legacy", os.path.join(HERE, "legacy", "hs3_validator_draft04_pre_patch.py"))
        old = importlib.util.module_from_spec(spec); sys.modules['legacy'] = old; spec.loader.exec_module(old)
        rnd = random.Random(1729)
        n = 0
        for _ in range(400):
            i = rnd.randrange(0, len(NDS) - 400)
            L = rnd.choice((15, 40, 90, 200))
            q = NDS[i:i + L]
            if rnd.random() < 0.5:
                q = re.sub(r"\s+", lambda m: rnd.choice([" ", "  ", "\n ", "\t"]), q)
            if rnd.random() < 0.25:
                q = q.replace("\u2019", "'")
            if rnd.random() < 0.15:
                q = q[: len(q) // 2] + " ... " + q[len(q) // 2:]
            a = old.validate_occurrence("c", NDS, 0, q, 300)
            b = v.validate_occurrence("c", NDS, 0, q, 300)
            self.assertEqual((a.valid, a.cls, a.start, a.end, a.failures, a.match_count, a.norm_len, a.normalized, a.probable_splice),
                             (b.valid, b.cls, b.start, b.end, b.failures, b.match_count, b.norm_len, b.normalized, b.probable_splice))
            n += 1
        self.assertEqual(n, 400)

if __name__ == "__main__":
    unittest.main(verbosity=2)
