"""Test Reporter."""

from pathlib import Path

import pandas
import pytest

from reportl._reporter import (
    Heading,
    Paragraph,
    PlainDocument,
    Prelude,
    Reporter,
    Table,
    TypstContent,
)
from reportl._testreport import TestReportDocument


class TestTypstContents:
    def test_paragraph_content(self):
        assert isinstance(Paragraph(), TypstContent)

    def test_paragraph_returns_content(self):
        p = Paragraph()
        assert p.get_content_string() == ""

    def test_paragraph_with_content(self):
        p = Paragraph("TEST")
        assert p.get_content_string() == "#par([TEST])\n"

    def test_heading(self):
        assert isinstance(Heading("My Heading"), TypstContent)

    def test_heading_get_content_string(self):
        h = Heading("My Heading")

        assert h.get_content_string() == "#heading(depth: 1, [My Heading])"

    def test_heading_with_level(self):
        h = Heading("My Heading", level=4)

        assert h.get_content_string() == "#heading(depth: 4, [My Heading])"

    def test_pandas_table(self):
        df = pandas.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6], "c": [7, 8, 9]})
        t = Table(df)

        assert (
            t.get_content_string()
            == "#table(columns: 3,table.header([a],[b],[c],),[1],[4],[7],[2],[5],[8],[3],[6],[9])"
        )

    def test_mixed_numeric_table_preserves_id(self) -> None:
        frame = pandas.DataFrame({"ID": [9007199254740993], "V": [4.62]})
        assert Table(frame).get_content_string() == (
            "#table(columns: 2,table.header([ID],[V],),[9007199254740993],[4.62])"
        )

    @pytest.mark.parametrize(
        ("frame", "expected"),
        [
            (
                pandas.DataFrame({"ID": [17, 18], "V": [4.96, 4.62]}),
                "#table(columns: 2,table.header([ID],[V],),[17],[4.96],[18],[4.62])",
            ),
            (
                pandas.DataFrame(
                    [[1, 2, 3]],
                    columns=["B", "A", "B"],
                    index=pandas.Index(["hidden"], name="row"),
                ),
                "#table(columns: 3,table.header([B],[A],[B],),[1],[2],[3])",
            ),
            (
                pandas.DataFrame(
                    {
                        "ID": pandas.Series([7, pandas.NA], dtype="Int64"),
                        "V": [float("nan"), 4.62],
                    }
                ),
                "#table(columns: 2,table.header([ID],[V],),[7],[nan],[<NA>],[4.62])",
            ),
            (
                pandas.DataFrame({"*Stadt*": ["München", ""], "°C": [17, "*18*"]}),
                "#table(columns: 2,table.header([*Stadt*],[°C],),[München],[17],[],[*18*])",
            ),
            (
                pandas.DataFrame(columns=["ID", "V"]),
                "#table(columns: 2,table.header([ID],[V],))",
            ),
        ],
        ids=["mixed", "duplicate-columns", "missing", "markup", "header-only"],
    )
    def test_table_rendering(self, frame: pandas.DataFrame, expected: str) -> None:
        original = frame.copy(deep=True)
        table = Table(frame)
        assert table.get_content_string() == expected
        assert table.get_content_string() == expected
        pandas.testing.assert_frame_equal(frame, original)

    def test_table_preserves_float32_display(self) -> None:
        frame = pandas.DataFrame({"V": pandas.Series([4.62], dtype="float32")})
        assert (
            Table(frame).get_content_string()
            == "#table(columns: 1,table.header([V],),[4.62])"
        )

    def test_table_without_columns(self) -> None:
        with pytest.raises(ValueError, match="at least one column"):
            Table(pandas.DataFrame()).get_content_string()

    def test_prelude(self):
        p = Prelude("This is my prelude-text!")

        assert p.get_content_string() == "This is my prelude-text!"

    def test_document_add_title(self):
        d = PlainDocument()
        d.add_title("Title")

        assert d.get_content_string() == "#set document(title: [Title])\n"

    def test_document_add_author(self):
        d = PlainDocument()
        d.add_author("Me")

        assert d.get_content_string() == '#set document(author: "Me")\n'

    def test_empty_document(self):
        d = PlainDocument()

        assert d.get_content_string() == ""


class TestReporter:
    @pytest.fixture
    def reporter(self):
        return Reporter(Path(""))

    def test_empty_reporter(self, reporter):
        assert len(reporter._contents) == 1
        assert isinstance(reporter._contents[0], PlainDocument)

    def test_reporter_with_prelude(self):
        r = Reporter(Path(""), prelude=Prelude("TEST"))

        assert len(r._contents) == 2
        assert isinstance(r._contents[0], Prelude)
        assert isinstance(r._contents[1], PlainDocument)

    def test_reporter_with_document_factory(self):
        def doc_factory() -> PlainDocument:
            d = PlainDocument()
            d.add_title("Generated Title")
            return d

        r = Reporter(Path(""), document_factory=doc_factory)

        assert len(r._contents) == 1
        assert isinstance(r._contents[0], PlainDocument)
        assert (
            r._contents[0].get_content_string()
            == "#set document(title: [Generated Title])\n"
        )

    def test_add_heading(self, reporter):
        reporter.add_heading("TEST")

        assert len(reporter._contents) == 2
        assert isinstance(reporter._contents[1], Heading)

    def test_add_heading_with_level(self, reporter):
        reporter.add_heading("TEST", level=2)

        assert len(reporter._contents) == 2
        assert isinstance(reporter._contents[1], Heading)
        assert (
            reporter._contents[1].get_content_string() == "#heading(depth: 2, [TEST])"
        )

    def test_add_text(self, reporter):
        reporter.add_text("My Text")

        assert len(reporter._contents) == 2
        assert isinstance(reporter._contents[1], Paragraph)

    def test_add_custom_content_type(self, reporter):
        class CustomContentType:
            def get_content_string(self) -> str:
                return "CUSTOM CONTENT STRING"

        custom_content = CustomContentType()

        reporter.add_custom_content(custom_content)

        assert len(reporter._contents) == 2
        assert reporter._contents[1] is custom_content

    def test_add_custom_content_raises_type_error_if_not_typst_content(self, reporter):
        with pytest.raises(TypeError, match="is not of type `TypstContent`."):
            reporter.add_custom_content(object())

    def test_add_table(self, reporter):
        df = pandas.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6], "c": [7, 8, 9]})

        reporter.add_table(df)

        assert len(reporter._contents) == 2
        assert isinstance(reporter._contents[1], Table)


class TestReporterGeneratesOutput:
    @pytest.fixture
    def output_typst_file(self, tmp_path):
        return tmp_path / "output.pdf.typ"

    @pytest.fixture
    def output_pdf(self, tmp_path) -> Path:
        return tmp_path / "output.pdf"

    @pytest.fixture
    def reporter(self, output_pdf) -> Reporter:
        return Reporter(output_pdf)

    def test_report_file(self, reporter, output_pdf):
        assert reporter.report_file == output_pdf

    def test_reporter_create_report(self, reporter, output_pdf: Path):
        reporter.add_text("TEST")

        output_dir = output_pdf.parent
        report = reporter.create_report()

        assert report.output.is_file()

        assert report.output.parent == output_dir

        typst_file = output_dir / "output.pdf.typ"

        assert typst_file.exists()
        assert typst_file.is_file()

        file_content = typst_file.read_text()
        assert file_content == "#par([TEST])\n"

    def test_reporter_can_save_typst_without_compiling(self, reporter, output_pdf):
        reporter.add_text("SOURCE ONLY")

        result = reporter.create_report(compile_pdf=False)

        assert result.source == output_pdf.with_name("output.pdf.typ")
        assert result.source.read_text(encoding="utf-8") == "#par([SOURCE ONLY])\n"
        assert not output_pdf.exists()

    def test_reporter_create_multiple_texts(self, reporter, output_pdf):
        reporter.add_text("ABC")
        reporter.add_text("CDF")

        reporter.create_report()

        typst_file = output_pdf.parent / "output.pdf.typ"

        assert typst_file.is_file()

        assert typst_file.read_text() == "#par([ABC])\n" + "#par([CDF])\n"

    def test_reporter_add_heading(self, reporter, output_typst_file, output_pdf):
        reporter.add_heading("My Heading")

        reporter.create_report()

        assert output_typst_file.is_file()
        assert output_pdf.is_file()

        assert output_typst_file.read_text() == "#heading(depth: 1, [My Heading])"

    def test_report_with_title_and_author(self, output_pdf, output_typst_file):
        def doc_factory() -> TestReportDocument:
            return TestReportDocument(title="My Title", author="Me")

        r = Reporter(output_pdf, document_factory=doc_factory)

        r.create_report()

        assert output_typst_file.is_file()

        assert (
            output_typst_file.read_text()
            == '#set document(title: [My Title])\n#set document(author: "Me")\n'
        )
