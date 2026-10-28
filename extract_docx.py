
import zipfile
import xml.etree.ElementTree as ET
import sys
import os

def extract_text(zip_file, path_in_zip):
    try:
        with zipfile.ZipFile(zip_file) as z:
            with z.open(path_in_zip) as f:
                content = f.read()
                return content
    except Exception as e:
        print(f"Error reading {path_in_zip}: {e}")
        return None

def main():
    docx_path = "IntelliFlow_Project_Proposal.docx"
    content = extract_text(docx_path, 'word/document.xml')
    if not content:
        return

    root = ET.fromstring(content)
    
    # Namespaces
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    
    output = []
    for p in root.findall('.//w:p', ns):
        text = []
        for r in p.findall('.//w:r', ns):
            for t in r.findall('.//w:t', ns):
                if t.text:
                    text.append(t.text)
        if text:
            output.append(''.join(text))
    
    with open('output.txt', 'w', encoding='utf-8') as f:
        f.write('\n'.join(output))

if __name__ == '__main__':
    main()
