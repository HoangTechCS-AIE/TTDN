from docx import Document
from docx.document import Document as _Document
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph

def iter_block_items(parent):
    if isinstance(parent, _Document):
        parent_elm = parent.element.body
    else:
        parent_elm = parent._element
        
    for child in parent_elm.iterchildren():
        if isinstance(child, CT_P):
            yield Paragraph(child, parent)
        elif isinstance(child, CT_Tbl):
            yield Table(child, parent)

try:
    doc = Document("publics/1. Quy Chế Lương.docx")
    for i, block in enumerate(iter_block_items(doc)):
        if i < 15:
            if isinstance(block, Paragraph):
                print(f"P ({block.style.name if block.style else ''}): {block.text[:50]}")
            else:
                print(f"T: {len(block.rows)} rows")
except Exception as e:
    print(e)
