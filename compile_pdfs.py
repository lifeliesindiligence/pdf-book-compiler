"""Compile a manifest into one PDF with bidirectional navigation."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pymupdf as pdf


INK = (0.11, 0.25, 0.22)
FONT = 'china-s'
ROWS = 17


def read_chapters(manifest, base):
    chapters = manifest['chapters']
    if not isinstance(chapters, list) or not chapters:
        raise ValueError('chapters must be a non-empty list')
    for chapter in chapters:
        path = (base / chapter['path']).resolve(strict=True)
        first, last = chapter['first'], chapter['last']
        with pdf.open(path) as source:
            if source.needs_pass or not source.is_pdf:
                raise ValueError(f'Unreadable PDF: {path}')
            if type(first) is not int or type(last) is not int or not 1 <= first <= last <= len(source):
                raise ValueError(f'Invalid page range: {path} ({first}–{last})')
        yield chapter['title'], path, first - 1, last - 1


def fit_text(page, rect, text, fontsize):
    for size in range(fontsize, 6, -1):
        remaining = page.insert_textbox(rect,text,fontname=FONT,fontsize=size,color=INK)
        if remaining >= 0:
            return
    raise ValueError(f'Text does not fit: {text}')


def find_corner(page):
    width, height = page.rect.width, page.rect.height
    for top in [15, height-34]:
        for left in [width-100, 15]:
            box = pdf.Rect(left, top, left+84, top+19)
            if not page.rect.contains(box):
                continue
            region = page.get_pixmap(clip=box+(-2,-2,2,2),dpi=100,colorspace=pdf.csGRAY)
            if region.width and min(region.samples) >= 247:
                return box
    return None


def append_chapter(book, path, first, last, directory_page):
    chapter_page = len(book)
    with pdf.open(path) as source:
        book.insert_pdf(source,from_page=first,to_page=first,links=False,annots=False,widgets=False)
        page = book[chapter_page]
        if page.rotation:
            page.remove_rotation()
        box = find_corner(page)
        extended = not box
        if extended:
            area = page.rect
            media = page.mediabox
            if page.cropbox != media:
                raise ValueError(f'Page {first+1} of {path.name} has a non-default crop box and no blank corner. Supply a page with room for navigation.')
            page.set_mediabox(pdf.Rect(media.x0,media.y0-36,media.x1,media.y1))
            box = pdf.Rect(max(6,area.width-100),area.height+8,area.width-16,area.height+27)
        page.draw_rect(box, color=(.57,.72,.67),fill=(.95,.98,.97),width=.65)
        fit_text(page,box+(7,2,-3,0),'返回目录',10)
        page.insert_link({'kind':pdf.LINK_GOTO,'from':box,'page':directory_page})
        if first<last:
            book.insert_pdf(source,from_page=first+1,to_page=last,links=False,annots=False,widgets=False)
    return chapter_page, extended


def render_directory(page, title, entries):
    fit_text(page,pdf.Rect(45,46,550,113),title,23)
    fit_text(page,pdf.Rect(47,116,480,143),'目录',16)
    for i,(label,target) in enumerate(entries):
        y = 151 + i * 37
        fit_text(page,pdf.Rect(48,y+2,485,y+30),label,12)
        page.insert_text((500,y+17),str(target+1),fontname='helv',fontsize=11,color=INK)
        page.draw_line((46,y+30),(548,y+30),color=(.83,.89,.87),width=.6)
        page.insert_link({'kind':pdf.LINK_GOTO,'from':pdf.Rect(46,y,548,y+30),'page':target})


def compile_book(manifest_path, output):
    manifest_path = manifest_path.resolve(strict=True)
    base = manifest_path.parent
    manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
    chapters = list(read_chapters(manifest,base))
    title = manifest['title']
    if not isinstance(title,str) or not title.strip() or any(not isinstance(label,str) or not label.strip() for label,*_ in chapters):
        raise ValueError('The book title and chapter titles must be nonempty strings')
    if output.exists():
        raise FileExistsError(f'Choose a new output path: {output}')
    cover = manifest.get('cover')
    directory_count = (len(chapters)+ROWS-1)//ROWS
    expected = []
    extended = 0
    with TemporaryDirectory(dir=output.parent) as temp, pdf.open() as book:
        candidate = Path(temp)/'book.pdf'
        if cover:
            with pdf.open((base/cover).resolve(strict=True)) as source:
                if source.needs_pass or not source.is_pdf or len(source) != 1:
                    raise ValueError('Cover must be an unencrypted one-page PDF')
                book.insert_pdf(source,links=False,annots=False,widgets=False)
        index_start = len(book)
        toc = [[1,'封面',1]] if cover else []
        for i in range(directory_count):
            book.new_page(width=595,height=842)
            toc.append([1,'目录' if i==0 else f'目录 {i+1}',index_start+i+1])
        for i,(label,path,first,last) in enumerate(chapters):
            directory = index_start+i//ROWS
            target, grew = append_chapter(book,path,first,last,directory)
            extended += grew
            toc.append([1,label,target+1])
            expected.append((label,target,directory))
        for directory in range(index_start,index_start+directory_count):
            render_directory(book[directory],title,[(label,target) for label,target,at in expected if at==directory])
        book.set_toc(toc)
        book.set_metadata({'title':title})
        book.save(candidate,garbage=4,deflate=True)
        with pdf.open(candidate) as checked:
            assert len(checked)==index_start+directory_count+sum(last-first+1 for _,_,first,last in chapters)
            assert checked.get_toc()==toc
            for _,target,directory in expected:
                assert [link['page'] for link in checked[target].get_links()]==[directory]
                assert target in [link['page'] for link in checked[directory].get_links()]
        candidate.rename(output)
    return len(chapters), extended


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    chapters, extended = compile_book(args.manifest,args.output.resolve())
    print(f'{chapters} chapters verified. Pages extended for navigation: {extended}.')
