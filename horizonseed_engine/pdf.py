"""Minimal stdlib PDF writer (text pages, Helvetica). No dependencies."""
import textwrap

def _esc(s): return s.replace("\\","\\\\").replace("(","\\(").replace(")","\\)")

def write_pdf(path, title, sections):
    """sections: list of (heading, body_text)"""
    lines=[title,""]
    for h,body in sections:
        lines.append(h)
        for para in body.split("\n"):
            lines.extend(textwrap.wrap(para, 95) or [""])
        lines.append("")
    pages=[lines[i:i+45] for i in range(0,len(lines),45)] or [[title]]
    objects=[]  # (num, bytes)
    # 1 catalog, 2 pages, 3 font, then per page: page obj + content obj
    page_nums=[4+2*i for i in range(len(pages))]
    objects.append((1,b"<< /Type /Catalog /Pages 2 0 R >>"))
    kids=" ".join(f"{n} 0 R" for n in page_nums)
    objects.append((2,f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode()))
    objects.append((3,b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"))
    for i,page_lines in enumerate(pages):
        content=["BT /F1 11 Tf 50 790 Td 14 TL"]
        for ln in page_lines:
            safe=ln.encode("latin-1","replace").decode("latin-1")
            content.append(f"({_esc(safe)}) Tj T*")
        content.append("ET")
        stream="\n".join(content).encode("latin-1")
        objects.append((page_nums[i],
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Contents {page_nums[i]+1} 0 R /Resources << /Font << /F1 3 0 R >> >> >>".encode()))
        objects.append((page_nums[i]+1,
            b"<< /Length "+str(len(stream)).encode()+b" >>\nstream\n"+stream+b"\nendstream"))
    out=b"%PDF-1.4\n"; offsets={}
    for num,body in sorted(objects):
        offsets[num]=len(out)
        out+=f"{num} 0 obj\n".encode()+body+b"\nendobj\n"
    xref=len(out); n=max(offsets)+1
    out+=f"xref\n0 {n}\n0000000000 65535 f \n".encode()
    for i in range(1,n):
        out+=f"{offsets[i]:010d} 00000 n \n".encode()
    out+=f"trailer\n<< /Size {n} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    open(path,"wb").write(out)
    return path
