import codecs,json,tempfile,unittest
from pathlib import Path
from encoding_check import inspect_bytes,run,canonical
from capture import read_bytes,safe_file,MAX_BYTES
ROOT=Path(__file__).resolve().parents[1]
class EncodingTests(unittest.TestCase):
 def fixture(self,name):return (ROOT/'fixtures'/name).read_bytes()
 def test_utf8_bom_selects_strict_sig_decoder(self):
  r=inspect_bytes(self.fixture('utf8-bom.bin'));self.assertEqual(r['selected_decoder'],'utf-8-sig');self.assertEqual(r['status'],'pass')
 def test_windows1252_declared_decodes_and_utf8_fails(self):
  r=inspect_bytes(self.fixture('windows-1252.bin'));self.assertEqual(r['selected_decoder'],'cp1252');self.assertEqual(r['decodes']['utf-8']['status'],'fail')
 def test_illegal_utf8_reports_byte_offset(self):
  r=inspect_bytes(self.fixture('invalid-utf8.bin'));self.assertEqual(r['status'],'review');self.assertIsNone(r['selected_decoder']);self.assertIn('byte_start',r['decodes']['utf-8'])
 def test_bom_declaration_conflict_review(self):self.assertIn('BOM conflicts with declared charset',inspect_bytes(self.fixture('conflicting-bom.bin'))['issues'])
 def test_ascii_ambiguity_is_review(self):
  r=inspect_bytes(b'plain ASCII');self.assertEqual(r['decodes']['utf-8']['status'],'pass');self.assertEqual(r['status'],'review')
 def test_unknown_charset_is_not_guessed(self):
  r=inspect_bytes(self.fixture('unknown-label.bin'));self.assertIsNone(r['selected_decoder'])
 def test_inline_utf8_never_implies_original_encoding(self):
  r=inspect_bytes(self.fixture('inline-utf8.bin'),representation='sdk-inline-utf8');self.assertEqual(r['status'],'review');self.assertIsNone(r['selected_decoder'])
 def test_http_declaration_conflicting_with_meta_review(self):self.assertIn('declared charsets disagree',inspect_bytes(b'<meta charset="utf-8">','windows-1252')['issues'])
 def test_utf32_bom_checked_before_utf16(self):
  r=inspect_bytes(codecs.BOM_UTF32_LE+'Guide'.encode('utf-32-le'));self.assertEqual(r['bom'],'utf-32-le');self.assertEqual(r['selected_decoder'],'utf-32')
 def test_non_meta_charset_text_is_not_declaration(self):self.assertEqual(inspect_bytes(b'<p>charset=windows-1252</p>')['declared_charsets'],[])
 def test_no_modification_of_input_binary(self):
  b=self.fixture('invalid-utf8.bin');inspect_bytes(b);self.assertEqual(self.fixture('invalid-utf8.bin'),b)
 def test_empty_body_review(self):self.assertEqual(inspect_bytes(b'','utf-8')['status'],'review')
 def test_original_fixture_counts(self):
  with tempfile.TemporaryDirectory() as tmp:
   r=run(ROOT/'fixtures/manifest.json',Path(tmp)/'report');self.assertEqual(r['summary'],{'pages':7,'passed':2,'review':5})
 def test_unsupported_codec_is_not_arbitrary_code_transform(self):self.assertIsNone(canonical('rot_13'))
 def test_limits_and_path_traversal(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'large';p.write_bytes(b'x'*(MAX_BYTES+1))
   with self.assertRaises(ValueError):read_bytes(p)
   with self.assertRaises(ValueError):safe_file(tmp,'../escape')
if __name__=='__main__':unittest.main()
