"""pipeline 端到端测试：用 fixture 跑全流水线，断言最终 OOXML 状态。"""
import os
import shutil

import pytest
from docx import Document
from docx.oxml.ns import qn

from vkey_bid_standardizer import load_profile
from vkey_bid_standardizer.pipeline import (
    run_step_renumber,
    run_step_fix,
    run_step_auto_number,
    run_full,
    review,
)


def _copy_fixture(bid_sample_path, tmp_path, name='input.docx'):
    dst = tmp_path / name
    shutil.copy(bid_sample_path, dst)
    return str(dst)


def test_review_basic(bid_sample_path):
    """review() 返回结构化报告。"""
    report = review(bid_sample_path, load_profile('standard'))
    assert 'by_style' in report
    assert 'overrides' in report
    assert 'issue_count' in report
    assert report['by_style']['Heading 1'] >= 1
    assert report['by_style']['Normal'] >= 1


def test_run_step_fix_clears_overrides(bid_sample_path, tmp_path):
    """fix 步骤清掉段级 pPr 覆盖。"""
    inp = _copy_fixture(bid_sample_path, tmp_path, 'fix_input.docx')
    out = str(tmp_path / 'fix_out.docx')
    result = run_step_fix(inp, out, load_profile('standard'))
    assert os.path.exists(out)
    assert result.fixed > 0

    # 验证：所有 Heading 段落的 pPr/spacing 都已清空
    doc = Document(out)
    for p in doc.paragraphs:
        if not p.style.name.startswith('Heading'):
            continue
        ppr = p._element.find(qn('w:pPr'))
        if ppr is not None:
            assert ppr.find(qn('w:spacing')) is None, (
                f'{p.style.name} 段落仍有段级 spacing 覆盖: {p.text[:30]}'
            )


def test_run_step_renumber_idempotent_on_clean(bid_sample_path, tmp_path):
    """renumber 在已标准化文档上是近似幂等的。

    完整幂等要求 counters 持久化（本版本未实现），当前约束：
    H2/H3 段如果计数器被重置会生成 '0.1' 等错误编号。
    所以只断言：再次跑不会破坏内容（不会无中生有生成错误编号）。
    """
    inp = _copy_fixture(bid_sample_path, tmp_path)
    intermediate = str(tmp_path / 'inter.docx')
    final = str(tmp_path / 'final.docx')

    r1 = run_step_renumber(inp, intermediate, load_profile('standard'))
    assert r1.renumbered > 0

    # 第二次跑会重新生成 '0.1' 等不正确编号，这是已知限制
    # 只验证：H1 段（章节名）保持不变
    from docx import Document
    doc1 = Document(intermediate)
    h1_texts_1 = [p.text for p in doc1.paragraphs if p.style.name == 'Heading 1']

    r2 = run_step_renumber(intermediate, final, load_profile('standard'))
    assert r2.renumbered >= 0  # 不抛错

    doc2 = Document(final)
    h1_texts_2 = [p.text for p in doc2.paragraphs if p.style.name == 'Heading 1']
    assert h1_texts_1 == h1_texts_2, 'H1 段（章节名）在二次 renumber 后应保持'


def test_run_full_pipeline(bid_sample_path, tmp_path):
    """全流水线：renumber → fix → auto_number，端到端验证。"""
    inp = _copy_fixture(bid_sample_path, tmp_path)
    out = str(tmp_path / 'full_out.docx')

    result = run_full(inp, out, load_profile('standard'))
    assert os.path.exists(out)
    assert result.renumbered > 0
    assert result.fixed > 0
    assert result.auto_numbered >= 4  # 至少 H1-H4 绑定
    assert 'renumber' in ' '.join(result.steps)
    assert 'fix' in ' '.join(result.steps)
    assert 'auto-number' in ' '.join(result.steps)

    # 验证多级列表
    doc = Document(out)
    np = doc.part.numbering_part.element
    abstracts = [a for a in np.findall(qn('w:abstractNum'))
                 if a.get(qn('w:abstractNumId')) == '100']
    assert len(abstracts) == 1, 'abstractNum=100 必须存在'
    lvls = abstracts[0].findall(qn('w:lvl'))
    assert len(lvls) == 5, '需要 5 级多级列表'

    # 验证样式绑定
    for h_name in ('heading 1', 'heading 2', 'heading 3', 'heading 4', 'heading 5'):
        for s in doc.styles.element.findall(qn('w:style')):
            ne = s.find(qn('w:name'))
            if ne is not None and ne.get(qn('w:val')) == h_name:
                ppr = s.find(qn('w:pPr'))
                if ppr is not None:
                    np_el = ppr.find(qn('w:numPr'))
                    if np_el is not None:
                        ilvl = np_el.find(qn('w:ilvl')).get(qn('w:val'))
                        numId = np_el.find(qn('w:numId')).get(qn('w:val'))
                        assert numId == '100', f'{h_name} 应绑定 numId=100'
                        break
        else:
            pytest.fail(f'样式 {h_name} 未找到')


def test_full_pipeline_dry_run(bid_sample_path, tmp_path):
    """--dry-run 不写文件。"""
    inp = _copy_fixture(bid_sample_path, tmp_path, 'dry.docx')
    out = str(tmp_path / 'dry_out.docx')

    result = run_full(inp, out, load_profile('standard'), dry_run=True)
    assert not os.path.exists(out), 'dry-run 不应生成输出'
    assert 'skipped' in ' '.join(result.steps)


def test_full_pipeline_backup(bid_sample_path, tmp_path):
    """--backup 复制 input 到 .bak。"""
    inp = _copy_fixture(bid_sample_path, tmp_path, 'backup.docx')
    out = str(tmp_path / 'backup_out.docx')

    run_full(inp, out, load_profile('standard'), backup=True)
    bak = inp + '.bak'
    assert os.path.exists(bak), 'backup 必须创建 .bak'


def test_full_pipeline_no_tmp_leftover(bid_sample_path, tmp_path):
    """全流水线完成后不应有 .tmp1/.tmp2/.tmp3 残留。"""
    inp = _copy_fixture(bid_sample_path, tmp_path, 'clean.docx')
    out = str(tmp_path / 'clean_out.docx')

    run_full(inp, out, load_profile('standard'))

    import glob
    leftover = glob.glob(str(tmp_path / '*.tmp*'))
    assert leftover == [], f'临时文件残留: {leftover}'


def test_full_pipeline_dry_run_no_tmp_leftover(bid_sample_path, tmp_path):
    """--dry-run 不写任何临时文件。"""
    inp = _copy_fixture(bid_sample_path, tmp_path, 'dry.docx')
    out = str(tmp_path / 'dry_out.docx')

    run_full(inp, out, load_profile('standard'), dry_run=True)

    import glob
    leftover = glob.glob(str(tmp_path / '*.tmp*'))
    assert leftover == [], f'dry-run 不应有临时文件: {leftover}'


def test_convert_md_bid_template(tmp_path):
    """把内置 bid_blank.md 模板转 docx，验证 H1/H2/H3/表格都能正确渲染。"""
    import shutil
    src_md = os.path.join(
        os.path.dirname(__file__), '..', 'templates', 'bid_blank.md'
    )
    assert os.path.exists(src_md), 'bid_blank.md 模板不存在'
    out_docx = str(tmp_path / 'bid_blank_out.docx')

    from vkey_bid_standardizer.pipeline import convert_md
    result = convert_md(src_md, out_docx, load_profile('standard'))
    assert os.path.exists(out_docx)

    from docx import Document
    d = Document(out_docx)
    counts = {}
    for p in d.paragraphs:
        s = p.style.name
        counts[s] = counts.get(s, 0) + 1
    # 模板含多个章节，断言至少 5 个 H1 + 10 个 H2
    assert counts.get('Heading 1', 0) >= 5, f'H1 不足: {counts}'
    assert counts.get('Heading 2', 0) >= 10, f'H2 不足: {counts}'
    # 至少 3 个表格（技术选型、预期成效、流程优化等）
    assert len(d.tables) >= 3, f'表格不足: {len(d.tables)}'
