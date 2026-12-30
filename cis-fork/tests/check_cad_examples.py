"""Inspect a saved demo DBC or DbLib offline. Never open its referenced files."""
import argparse
from configparser import ConfigParser, Error as IniError
from pathlib import Path
import xml.etree.ElementTree as ET


DSNS = {'capture': 'DemoCapture', 'full': 'DemoCaptureFull',
        'ru': 'DemoCaptureRU', 'altium': 'DemoAltium'}
FIELDS = 'PartNumber PartType SchematicPart PCBFootprint Value Description Note'.split()
EXTRA = ['PSpiceModel', 'Datasheet']
CYRILLIC = 'Номер Тип Символ Корпус Номинал Описание Примечание Модель Документ'.split()
ROLES = {'PartNumber': '1', 'PartType': '2', 'SchematicPart': '3',
         'PCBFootprint': '4', 'PSpiceModel': '5'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def capture(raw, dsn, full, *, cyrillic=False):
    require(b'<!DOCTYPE' not in raw.upper() and b'\0' not in raw, 'Expected plain UTF-8 DBC XML')
    root = ET.fromstring(raw)
    require(root.findtext('DSNName') == dsn, 'Check DBC DSN')
    tables = [t for t in root.findall('DbTableCfg') if t.findtext('TableUsed') == '1']
    require(len(tables) == 1 and tables[0].findtext('TableName') == 'Component',
            'Enable only Component')
    fields = tables[0].findall('DbFieldDef')
    names = FIELDS + (EXTRA if full else [])
    columns = CYRILLIC if cyrillic else names
    require([f.findtext('DBFieldName') for f in fields] == columns, 'Check DBC columns and order')
    if cyrillic:
        print('PASS all nine Cyrillic database column names in the saved DBC')
    destinations = {'PartNumber': 'PartNumber', 'PCBFootprint': 'PCB Footprint',
                    'Value': 'Value', 'Description': 'Description'}
    optional = {'PartType': ('PartType', 'Part Type'), 'Note': ('Note',)}
    transferred, links = [], []
    for field, name, column in zip(fields, names, columns):
        get = field.findtext
        for attr, expected in [('DBFieldType', '12'), ('DBFieldLength', '64'),
                               ('Key', '1' if name == 'Value' else '0')]:
            require(get(attr) == expected, f'Check DBC {name} {attr}')
        require(get('PropertyType') == ROLES.get(name, '0'), f'Check DBC {name} role')
        require(get('Ignore') in ('0', '1'), f'Check DBC {name} transfer flag')
        enabled = get('Ignore') == '0'
        if enabled:
            transferred.append(column)
        prop = get('FieldName')
        # The localized wizard can retain a source name as its design property.
        if cyrillic and prop == column:
            prop = destinations.get(name, name)
        if name in destinations:
            require(enabled and prop == destinations[name], f'Check {name} transfer and name')
        elif name in optional:
            require((enabled and prop in optional[name]) or (not enabled and not full),
                    f'Check {name} transfer and name')
        elif name in EXTRA:
            # Step 6 copies a value. Step 7 controls document links independently.
            require(not enabled or prop == name, f'Check {name} transfer name')
            print(name, 'transfer', 'on' if enabled else 'off')
        else:
            require(not enabled, f'Turn transfer off for {name}')
        require(get('Browse') in ('0', '1'), f'Check DBC {name} Browse')
        if get('Browse') == '1':
            links.append(column)
    print('Transfer to Design:', ', '.join(transferred))
    print('Browsable:', ', '.join(links) or 'none')
    if full:
        require(links == [columns[names.index('Datasheet')]], 'Mark only the document column as browsable')
    elif links:
        print('WARN Step 7 should be empty in the starter. Do not open these values as links.')
    print('PASS DBC source, columns, key and transfer checks')


def altium(raw, dsn):
    text = raw.decode('utf-16' if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else 'utf-8-sig')
    cfg = ConfigParser(interpolation=None)
    try:
        cfg.read_string(text)
    except IniError:
        raise ValueError('Check saved DbLib format') from None
    value = cfg.get('DatabaseLinks', 'ConnectionString', fallback='')
    require(value.rstrip(';').lower() == ('Provider=MSDASQL;DSN=' + dsn).lower(),
            'Check DbLib connection')
    require(any(cfg.get(s, 'TableName', fallback='') == 'Resistors'
                and cfg.get(s, 'Enabled', fallback='').lower() == 'true'
                for s in cfg.sections() if s.startswith('Table')), 'Enable Resistors')
    mappings = {}
    for section in cfg.sections():
        if section.startswith('FieldMap'):
            pairs = cfg.get(section, 'Options', fallback='').split('|')
            entry = dict(item.split('=', 1) for item in pairs if '=' in item)
            source = entry.get('FieldName')
            require(source and source not in mappings, 'Missing or duplicate DbLib field')
            mappings[source] = entry.get('ParameterName')
    for field in ('PartNumber', 'Description', 'Library Ref', 'Footprint Ref'):
        target = field if field == 'PartNumber' else '[' + field + ']'
        require(mappings.get('Resistors.' + field) == target, 'Check DbLib mapping for ' + field)
    # Altium can omit the default PartValue mapping from the saved document.
    require(mappings.get('Resistors.PartValue', 'PartValue') == 'PartValue', 'Check PartValue')
    print('PASS DbLib connection, enabled table and saved field mappings')
    print('Confirm Single key lookup, PartValue and both rows in the table browser.')


def inspect(profile, path, dsn=None):
    require(0 < path.stat().st_size < 2_000_000, 'Check saved document size')
    raw = path.read_bytes()
    if profile == 'altium':
        altium(raw, dsn or DSNS[profile])
    else:
        capture(raw, dsn or DSNS[profile], profile in ('full', 'ru'), cyrillic=profile == 'ru')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile', choices=DSNS)
    parser.add_argument('document', type=Path)
    parser.add_argument('--dsn', help='Override the example data source name')
    args = parser.parse_args()
    try:
        inspect(args.profile, args.document, args.dsn)
    except (OSError, ValueError, ET.ParseError) as exc:
        parser.exit(1, f'FAIL {exc}\n')
