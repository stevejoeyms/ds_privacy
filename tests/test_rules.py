import unittest

from privacy_guard import Scope


class Rules(unittest.TestCase):
    def setUp(self):
        self.s = Scope()

    def test_calendar(self):
        from privacy_guard.rules import valid_id
        self.assertTrue(valid_id("11010519491231002X"))
        self.assertTrue(valid_id("110105491231002"))
        self.assertFalse(valid_id("110105490231002"))

    def test_phone_variants(self):
        expected = self.s.mask("13800001234")
        self.assertTrue(expected.startswith("[phone_"))
        for prefix in ("", "86", "+86", "086", "0086", "(86)", "(+86)", "+86 (0) "):
            for sep in ("", " ", "-", "\xa0", "\u200b", "－"):
                for body in (
                    sep.join(("138", "0000", "1234")),
                    "138" + sep + "00001234",
                ):
                    for value in (
                        prefix + body,
                        (prefix + body).translate(
                            str.maketrans("0123456789+()", "０１２３４５６７８９＋（）")
                        ),
                    ):
                        with self.subTest(value=value):
                            self.assertEqual(
                                self.s.mask("电话：" + value + "。"),
                                "电话：" + expected + "。",
                            )
        for start in ("170", "190", "192", "196", "197", "199"):
            self.assertTrue(self.s.mask(start + "00001234").startswith("[phone_"))
        self.assertEqual(self.s.mask("tel:'13800001234"), "tel:'" + expected)

    def test_groups(self):
        samples = {
            "id": [
                "11010519491231002X",
                "110105 19491231 002 x",
                "１１０１０５１９４９１２３１００２Ｘ",
                "110105 000229 001".replace("000229", "960229"),
                "110105491231002",
            ],
            "email": [
                "a.b_c-d+test@abc.x.cn",
                "u＠例子．公司",
                "abc@xn--fsq.xn--55qx5d",
            ],
            "card": [
                "4111 1111-1111 1111",
                "３７８２８２２４６３１０００５",
                "3782-822463-10005",
                "30569309025904",
                "6222021234567890123",
            ],
            "landline": [
                "01012345678",
                "(021) 12345678 转 123",
                "0755-1234567#99",
                "+86 10 12345678 ext. 123",
                "0086 (010) 12345678 分机12",
                "02012345678x12",
                "010-12345678-12",
            ],
            "passport": ["G01234567", "e12345678", "ＥＡ１２３４５６７", "Ea 0123 456"],
            "permit": [
                "c12345678",
                "Ca0123456",
                "L12345678",
                "T12345678",
                "H01234567",
                "M-01234567",
            ],
            "plate": [
                "京A12345",
                "沪a·D12345",
                "粤B12345F",
                "京A-AB1234",
                "苏A1234挂",
                "川B1234学",
                "京A1234警",
                "粤Z1234港",
                "粤Z1234澳",
            ],
        }
        for kind, values in samples.items():
            for value in values:
                with self.subTest(value=value):
                    masked = self.s.mask("记录：" + value + "。")
                    self.assertRegex(masked, r"^记录：\[" + kind + r"_[a-z0-9]+\]。$")
                    self.assertEqual(self.s.mask(masked), masked)

    def test_label_overrides(self):
        for key, value in [
            ("手机号", "12012345678"),
            ("身份证", "11010520010229002X"),
            ("邮箱", '"测试 1" @x.cn'),
            ("银行卡", "0000000012345678"),
            ("账户", "12345"),
            ("座机", "12345678"),
            ("护照", "EO1234567"),
            ("台胞证", "01234567"),
            ("车牌", "临时123"),
        ]:
            with self.subTest(key=key):
                self.assertNotIn(value, self.s.mask(value, field=key))
                self.assertEqual(self.s.mask("", field=key), "")
        self.assertNotIn("01234567", self.s.mask("台胞证：01234567"))
        self.assertNotIn("12345678", self.s.mask("座机:12345678"))
        self.assertNotIn("01234567", self.s.mask("H0123456702"))
        for length in range(14, 20):
            self.assertNotIn("6" * length, self.s.mask("6" * length, field="银行卡"))

    def test_negative(self):
        for text in [
            "20261212",
            "2026-12-12",
            "1700000000000",
            "9913800001234999999999",
            "金额 1234.56",
            "LHGCM82633A004352",
            "400-123-4567",
            "800-123-4567",
            "@plugin 2.0.0",
            "138\t00001234",
            "138\n00001234",
            "京东订单",
            "SKU:EA1234567",
            "会员号：4111111111111111",
            "物流单号 123456789012345678",
            "时间戳 1700000000000",
        ]:
            with self.subTest(text=text):
                self.assertEqual(self.s.mask(text), text)

    def test_scope(self):
        number = "13800001234"
        token = self.s.mask(number)
        self.assertNotEqual(token, Scope().mask(number))
        order = self.s.mask(number, field="订单号")
        self.assertNotIn(number, order)
        self.assertNotEqual(order, token)
        self.assertNotEqual(self.s.mask("a@x.cn"), self.s.mask("a+test@x.cn"))
        self.assertEqual(
            self.s.mask("甲<a@x.cn>，mailto:b@x.cn。"),
            "甲<" + self.s.mask("a@x.cn") + ">，mailto:" + self.s.mask("b@x.cn") + "。",
        )
        self.assertNotIn("1234", self.s.mask("138****1234", field="手机"))
        self.s.close()
        with self.assertRaises(RuntimeError):
            self.s.mask(number)

    def test_boundaries(self):
        for text, leak in [
            ("身份证：110105 20010229 002X", "20010229"),
            ("010-12345678、12345679", "12345679"),
            ("E123456781CHN900101", "E12345678"),
            ("P<CHNEA12345678CHN", "EA1234567"),
            ("电话：120 1234 5678", "5678"),
            ("邮箱：中文名@example.cn", "example.cn"),
            ("手机：138****1234", "1234"),
        ]:
            with self.subTest(text=text):
                self.assertNotIn(leak, self.s.mask(text))
        self.assertEqual(
            self.s.mask("手机号：13800001234 100元"),
            "手机号：" + self.s.mask("13800001234") + " 100元",
        )
        self.assertEqual(
            self.s.mask("010-12345678、20261212元").split("、")[1], "20261212元"
        )
        self.assertNotEqual(self.s.mask("138-0000-1234", field="手机"), "[redacted]")
        self.assertEqual(self.s.mask("138****1234", field="手机"), "[redacted]")
        self.assertNotIn("13800001234", str(self.s.metadata()))

    def test_per_type_negatives(self):
        for kind, text in {
            "phone": "1712345678901",
            "id": "统一社会信用代码 91350100M000100Y43",
            "email": "@local/package 1.2.3",
            "card": "条码：4111111111111111",
            "landline": "工单号：01012345678",
            "passport": "SKU:EA1234567",
            "permit": "物流单号 C12345678",
            "plate": "零件号 京A12345",
        }.items():
            with self.subTest(kind=kind):
                self.assertEqual(self.s.mask(text), text)
        self.assertEqual(self.s.mask("138"), "138")
        self.assertEqual(self.s.mask("00001234"), "00001234")

    def test_variants_extra(self):
        for kind, values in {
            "phone": ["13800001234", "086-138-00001234", "0086 138 0000 1234"],
            "id": ["110105194912310011", "110105 491231 002", "110105 19491231 002 X"],
            "email": ["first+promo%40example.org", "A_b.C@TEST.NET", "A@例子.公司"],
            "card": ["62" + "9" * (digits - 2) for digits in range(14, 20)],
            "landline": [
                "+86(010)12345678",
                "0086-755-12345678",
                "(0755) 1234 5678#12",
            ],
            "passport": ["eA0000001", "g01234567"],
            "permit": [
                "CA0000001",
                "C12345678",
                "L00001234",
                "h12345678",
                "M1234567802",
                "T00001234",
            ],
            "plate": ["京A·12345", "沪B 12345A", "沪BF12345", "粤B-12345D"],
        }.items():
            for value in values:
                with self.subTest(value=value):
                    self.assertTrue(self.s.mask(value).startswith("[" + kind + "_"))
        self.assertTrue(
            self.s.mask("621111111111111", field="银行卡").startswith("[card_")
        )
        self.assertEqual(self.s.mask("H0123456702"), self.s.mask("H01234567"))
        self.assertEqual(
            self.s.mask("13800001234 20260101"),
            self.s.mask("13800001234") + " 20260101",
        )
        self.assertEqual(
            self.s.mask("13800001234 9021"), self.s.mask("13800001234") + " 9021"
        )
        self.assertEqual(
            self.s.mask("13800001234", field="手机号码"),
            self.s.mask(" 13800001234 ", field="手机号码"),
        )

    def test_callback(self):
        source = [
            "13800001234",
            "+8613800001234",
            "13900001111",
            "138****1234",
            "138****1234",
        ]
        masked, meta = self.s.column("手机号", source)
        self.assertEqual(masked[0], masked[1])
        self.assertNotEqual(masked[0], masked[2])
        self.assertEqual(meta["comparable"], [True, True, True, False, False])
        self.assertEqual(meta["represents"], "phone")
        self.assertEqual(meta["scope"], self.s.scope_id)
        self.assertNotIn(source[0], str(meta))
        self.assertNotEqual(meta["scope"], Scope().column("手机号", source)[1]["scope"])
        self.assertEqual(self.s.column("手机号", [masked[0]])[1]["comparable"], [False])

    def test_inline_natural_english_and_case(self):
        for phrase in (
            "Please provide your phone number and email address.",
            "Check mobile device and permit status",
            "Check microphone 2024",
        ):
            self.assertEqual(self.s.mask(phrase), phrase)
        self.assertEqual(self.s.mask("phone: 138••••1234."), "phone: [redacted].")
        self.assertEqual(self.s.mask("CRM手机号：138••••1234。"), "CRM手机号：[redacted]。")
        self.assertEqual(
            self.s.mask("phone number: 138 •••• 1234."), "phone number: [redacted]."
        )
        self.assertEqual(self.s.mask("email: a@invalid."), "email: [redacted].")
        self.assertEqual(self.s.mask("a@EXAMPLE.COM"), self.s.mask("a@example.com"))
        self.assertNotEqual(self.s.mask("A@example.com"), self.s.mask("a@example.com"))
