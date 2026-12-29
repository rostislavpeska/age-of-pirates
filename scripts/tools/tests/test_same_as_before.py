import xml.etree.ElementTree as ET

from scripts.tools import same_as_before as check


def diff(a, b, *allowed):
    return check.compare(ET.fromstring(a), ET.fromstring(b), allowed)


def test_plain_top_record_leaves_section(capsys):
    rows = [f'<tech name="plain{i}"/>' for i in range(30)]
    def tree(items):
        return "<techtreemods>" + "".join(items) + "</techtreemods>"
    assert diff(tree(rows), tree(rows[1:] + rows[:1]))
    assert "protected move plain0" in capsys.readouterr().out


def test_repeated_name_or_number():
    first = '<unit name="a" id="1"><dbid>1</dbid></unit>'
    for other in ('<unit name="a"/>', '<unit name="b" id="1"/>', '<unit name="b"><dbid>1</dbid></unit>'):
        assert diff(f"<r>{first}</r>", f"<r>{first}{other}</r>", "a#2", "b")


def test_one_english_text(capsys):
    xml = '<stringmods><stringtable><language><string _locid="12">one</string><string _locid="13">two</string></language></stringtable></stringmods>'
    assert diff(xml, xml.replace("two", "three")) == 1
    assert "changed 13" in capsys.readouterr().out


def test_case_and_spaces():
    xml = '<r><x mode="A">a b</x></r>'
    for a, b in (("mode", "Mode"), ("A", "a"), ("a b", "a  b")):
        assert diff(xml, xml.replace(a, b))


def test_removed():
    assert diff("<r><x/></r>", "<r/>") == 1


def test_stale_twin():
    xml = ET.fromstring("<r><x>old</x></r>")
    twin = check.xmbc.Compiler(xml).payload(xml)
    assert not check.verify(xml, twin, "test")
    xml[0].text = "new"
    assert check.verify(xml, twin, "test")


def test_comment_and_eol_only():
    assert not diff("<r>\r\n<!-- old --><x/></r>", "<r>\n<!-- new --><x/></r>")


def test_shift_and_announcement(capsys):
    assert not diff("<r><x/></r>", "<r><y/><x/></r>", "y")
    assert "shifted x" in capsys.readouterr().out
    assert diff("<r><x/><y/></r>", "<r><y/><x/></r>")


def test_file_pair_and_twin(tmp_path, capsys):
    a, b = tmp_path / "a.xml", tmp_path / "b.xml"
    a.write_text('<r><entry name="item">old</entry></r>')
    b.write_text('<r><entry name="item">new</entry></r>')
    assert check.main([str(a), str(b)]) == 1
    args = [str(a), str(b), "--allow", "item"]
    assert check.main(args) == 0
    payload, _ = check.xmbc.compile_xml(a)
    for path in (a, b):
        path.with_suffix(".xml.xmb").write_bytes(payload)
    assert check.main(args) == 1
    assert "stale twin after" in capsys.readouterr().out


def test_nested_records_and_repeated_fragments():
    xml = "<nuggetmods><nuggets><nugget><name>find</name></nugget></nuggets></nuggetmods>"
    assert not diff(xml, xml.replace("find", "other"), "find", "other")
    xml = "<abilitymods><same/><same/></abilitymods>"
    assert not diff(xml, xml)
    assert diff(xml, xml.replace("</abilitymods>", "<same/></abilitymods>"), "same#3")
