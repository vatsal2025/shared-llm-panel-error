import hashlib
import json
import sys
import zipfile
from pathlib import Path


NAMES_FILE = Path(__file__).resolve().parent / 'private' / 'anonymization_names.json'
SUBSTITUTIONS = [tuple(pair) for pair in json.loads(NAMES_FILE.read_text(encoding='utf-8'))] if NAMES_FILE.exists() else []
TEXT_SUFFIXES = {'.json', '.md', '.txt', '.py', '.tex', '.csv', '.html'}


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def replace_text(blob):
    text = blob.decode('utf-8')
    counts = {}
    for name, role in SUBSTITUTIONS:
        counts[role] = counts.get(role, 0) + text.count(name)
        text = text.replace(name, role)
    return text.encode('utf-8'), {role: count for role, count in counts.items() if count}


def replace_docx(source, target):
    counts = {}
    with zipfile.ZipFile(source) as archive, zipfile.ZipFile(target, 'x', zipfile.ZIP_DEFLATED) as output:
        for info in archive.infolist():
            blob = archive.read(info.filename)
            if info.filename.endswith(('.xml', '.rels')):
                blob, found = replace_text(blob)
                for name, count in found.items():
                    counts[name] = counts.get(name, 0) + count
            output.writestr(info, blob)
    return counts


def anonymize(folder):
    folder = Path(folder)
    records = {}
    for path in sorted(p for p in folder.rglob('*') if p.is_file()):
        relative = path.relative_to(folder).as_posix()
        original = path.read_bytes()
        if path.suffix == '.docx':
            temporary = path.with_suffix('.anon.docx')
            counts = replace_docx(path, temporary)
            temporary.replace(path)
        elif path.suffix in TEXT_SUFFIXES:
            blob, counts = replace_text(original)
            path.write_bytes(blob)
        else:
            counts = {}
        if counts:
            records[relative] = {'original_sha256': digest(original), 'anonymized_sha256': digest(path.read_bytes()), 'substitution_counts': counts}
    for path in folder.rglob('*'):
        if path.is_file() and path.suffix in TEXT_SUFFIXES:
            text = path.read_text(encoding='utf-8')
            if any(name in text for name, _ in SUBSTITUTIONS):
                raise ValueError('Name remains after anonymization: ' + str(path))
    return records


if __name__ == '__main__':
    result = anonymize(sys.argv[1])
    print(json.dumps(result, indent=1))
