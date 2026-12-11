# PDF 汇编成册

把多份 PDF 的选定页按清单装订成册。可加封面，自动生成可点击目录、章节书签，以及章首页的「返回目录」链接。适合把合卷拆成题目册和答案册，也适合整理讲义或实验资料。

- [技能入口](SKILL.md)
- [清单格式和运行方法](manifest.md)
- [Python 汇编脚本](compile_pdfs.py)

作为 Codex 技能使用时，将 `SKILL.md`、`manifest.md`、`compile_pdfs.py` 放入 `pdf-book-compiler` 技能目录。单独运行脚本需要 Python 3.10+ 和 PyMuPDF。

仓库使用合成清单说明用法。对实际试卷，请先核对物理页范围，并在交付前查看封面、实际跳转和正文。
