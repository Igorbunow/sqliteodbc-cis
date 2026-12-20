#!/usr/bin/env python3
"""Create an OrCAD CIS DBC copy with selected BIGINT fields mapped to VARCHAR."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
from xml.parsers import expat

ROOT = Path(__file__).resolve().parent


def candidates(data):
    """Map (table, DB column) to edits on UTF-8 byte spans, preserving all other bytes."""
    tree = ET.TreeBuilder()
    parser = expat.ParserCreate()
    spans = {}
    starts = {}

    def declaration(version, encoding, standalone):
        if encoding and encoding.lower() not in ('utf-8', 'utf8'):
            raise ValueError('Expected a UTF-8 DBC')

    def reject_dtd(*args):
        raise ValueError('DTD is not supported in a DBC')

    def begin(tag, attrs):
        node = tree.start(tag, attrs)
        if tag in ('DBFieldType', 'DBFieldPrecision', 'DBFieldLength'):
            starts[node] = parser.CurrentByteIndex

    def end(tag):
        node = tree.end(tag)
        if node in starts:
            start, stop = starts.pop(node), parser.CurrentByteIndex
            # Only plain decimal text inside a scalar element is editable.
            pattern = b'<' + tag.encode('ascii') + rb'\s*>\s*(-?[0-9]+)\s*'
            match = re.fullmatch(pattern, data[start:stop])
            if match:
                spans[node] = (start + match.start(1), start + match.end(1))

    if b'\0' in data:
        raise ValueError('Expected a UTF-8 DBC')
    parser.XmlDeclHandler = declaration
    parser.StartDoctypeDeclHandler = reject_dtd
    parser.StartElementHandler = begin
    parser.CharacterDataHandler = tree.data
    parser.EndElementHandler = end
    parser.Parse(data, True)
    root = tree.close()
    if root.tag != 'CFGManager' or root.find('DbTableCfg') is None:
        raise ValueError('Expected a Capture CIS CFGManager file with tables')

    def scalar(node, tag):
        items = node.findall(tag)
        if len(items) != 1 or len(items[0]) or not (items[0].text or '').strip():
            raise ValueError(f'Missing or ambiguous {tag}')
        return items[0]

    result = {}
    for table in root.findall('DbTableCfg'):
        for field in table.findall('DbFieldDef'):
            if not any((node.text or '').strip() == '-5' for node in field.findall('DBFieldType')):
                continue
            key = (scalar(table, 'TableName').text, scalar(field, 'DBFieldName').text)
            if key in result:
                raise ValueError('Duplicate BIGINT mapping in one table')
            edits = []
            for tag, value in (('DBFieldType', 12), ('DBFieldPrecision', 20), ('DBFieldLength', 20)):
                node = scalar(field, tag)
                if node not in spans:
                    raise ValueError(f'Expected plain digits in {tag}')
                start, stop = spans[node]
                old = int(data[start:stop])
                if tag == 'DBFieldLength' and old >= 20:
                    continue
                if old != value:
                    edits.append((start, stop, str(value).encode('ascii')))
            result[key] = edits
    return result


def convert(data, selected):
    """Return a copy with only the named SQL_BIGINT mappings changed."""
    fields = candidates(data)
    selected = set(selected)
    if not selected or not selected.issubset(fields):
        raise ValueError('Select existing BIGINT fields by exact table and DB column names')
    parts, pos = [], 0
    for start, stop, value in sorted(edit for key in selected for edit in fields[key]):
        parts.extend((data[pos:start], value))
        pos = stop
    parts.append(data[pos:])
    result = b''.join(parts)
    if candidates(result).keys() != fields.keys() - selected:
        raise ValueError('Unexpected change in BIGINT mappings')
    return result


def save_copy(source, original, selected, target):
    """Refuse changed input, in-place edits and replacement of existing files."""
    if target.suffix.lower() != '.dbc':
        raise ValueError('Choose a new file with the .DBC extension')
    result = convert(original, selected)
    if source.read_bytes() != original:
        raise ValueError('The source DBC changed. Reopen it before converting.')
    with target.open('xb') as out:
        out.write(result)
    if target.read_bytes() != result:
        raise OSError('Copy verification failed')
    return sha256(result).hexdigest()


def choose_fields(root, source, fields):
    from tkinter import ttk

    root.title('Capture CIS — BIGINT в DBC')
    panel = ttk.Frame(root, padding=12)
    panel.pack(fill='both', expand=True)
    panel.columnconfigure(0, weight=1)
    panel.rowconfigure(2, weight=1)
    ttk.Label(panel, text=source.name, wraplength=450).grid(sticky='w')
    ttk.Label(panel, text='В копии DBC выбранные поля получат тип VARCHAR(20).\n'
              'Для выбора нескольких строк удерживайте Ctrl.').grid(sticky='w', pady=8)
    view = ttk.Treeview(panel, columns=('table', 'column'), show='headings', height=7)
    for name, label in (('table', 'Таблица'), ('column', 'Поле BIGINT')):
        view.heading(name, text=label)
        view.column(name, width=215, minwidth=90)
    view.grid(row=2, column=0, sticky='nsew')
    scroll = ttk.Scrollbar(panel, command=view.yview)
    scroll.grid(row=2, column=1, sticky='ns')
    view.configure(yscrollcommand=scroll.set)
    rows = {view.insert('', 'end', values=key): key for key in fields}
    buttons = ttk.Frame(panel)
    buttons.grid(row=3, column=0, columnspan=2, sticky='ew', pady=(12, 0))
    selected = []

    def accept():
        selected.extend(rows[item] for item in view.selection())
        root.quit()

    def update(event=None):
        save.configure(state='normal' if view.selection() else 'disabled')

    ttk.Button(buttons, text='Выбрать все', command=lambda: view.selection_set(*rows)).pack(side='left')
    ttk.Button(buttons, text='Отмена', command=root.quit).pack(side='right')
    save = ttk.Button(buttons, text='Сохранить копию…', command=accept)
    save.pack(side='right', padx=8)
    view.bind('<<TreeviewSelect>>', update)
    if len(rows) == 1:
        view.selection_set(*rows)
    update()
    root.protocol('WM_DELETE_WINDOW', root.quit)
    root.bind('<Escape>', lambda event: root.quit())
    root.deiconify()
    root.mainloop()
    root.withdraw()
    return selected


def window(note):
    import tkinter as tk
    from tkinter import filedialog, messagebox

    root = tk.Tk()
    root.withdraw()
    formats = [('Capture CIS', '*.dbc *.DBC')]
    try:
        path = filedialog.askopenfilename(parent=root, title='Открыть исходный DBC', filetypes=formats)
        if not path:
            return 'CANCEL'
        source = Path(path)
        data = source.read_bytes()
        fields = candidates(data)
        note('BIGINT fields', len(fields))
        if not fields:
            messagebox.showinfo('Capture CIS', 'Полей BIGINT нет. Копия не создана.', parent=root)
            return 'NO BIGINT'
        selected = choose_fields(root, source, fields)
        if not selected:
            return 'CANCEL'
        while True:
            path = filedialog.asksaveasfilename(
                parent=root, title='Выберите новое имя DBC', filetypes=formats,
                initialdir=str(source.parent), initialfile=source.stem + '_Integer64.DBC',
                defaultextension='.DBC', confirmoverwrite=False)
            if not path:
                return 'CANCEL'
            try:
                digest = save_copy(source, data, selected, Path(path))
                break
            except FileExistsError:
                messagebox.showwarning('Capture CIS', 'Файл уже существует. Выберите другое имя.',
                                       parent=root)
        note('Fields changed', len(selected), 'SHA256', digest)
        messagebox.showinfo('Capture CIS', f'Изменено полей: {len(selected)}\nКопия проверена\n{path}',
                            parent=root)
        return 'PASS'
    except Exception as exc:
        messagebox.showerror('Capture CIS', str(exc), parent=root)
        raise
    finally:
        root.destroy()


def run(note):
    if len(sys.argv) == 1:
        return window(note)
    parser = argparse.ArgumentParser(description=__doc__, epilog='Run without arguments for the GUI.')
    parser.add_argument('source', type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--list', action='store_true', help='Show eligible fields without writing')
    action.add_argument('--field', nargs=2, action='append', metavar=('TABLE', 'COLUMN'))
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if bool(args.output) != bool(args.field):
        parser.error('Use --output with --field only')
    data = args.source.read_bytes()
    if args.list:
        fields = candidates(data)
        note('BIGINT fields', len(fields))
        for table, column in fields:
            print(f'{table}\t{column}')
    else:
        selected = {tuple(key) for key in args.field}
        digest = save_copy(args.source, data, selected, args.output)
        note('Fields changed', len(selected), 'SHA256', digest)
    return 'PASS'


def main():
    logs = ROOT / 'logs'
    logs.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    with (logs / f'dbc-{stamp}.log').open('x', encoding='utf-8') as log:
        def note(*values):
            print(*values, file=log, flush=True)
            if sys.stdout:
                print(*values, flush=True)

        try:
            note(run(note))
        except SystemExit as exc:
            note('FAIL arguments' if exc.code else 'HELP')
            raise
        except Exception as exc:
            # Keep paths, DSN and field names out of shared logs.
            note('FAIL', type(exc).__name__, str(exc) if isinstance(exc, ValueError) else '')
            if sys.stderr:
                print(exc, file=sys.stderr)
            return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
