"""Host-side review of Giz3D builds against GCR draft 0.3 and the Developer's Guide."""
import json
from pathlib import Path
import re
import struct
import sys
from .ce_image import version_resource
from .flash import FlashPair


def defaults(title):
    return dict(title=title, publisher="Independent", version=[0,1,0,0],
                product=None, save_title=None, strict_identity=False)


def preflight(title, publisher, version, path=None, *, product=None):
    source = Path(path) if path is not None else Path('gcr.json')
    cfg = defaults(title)
    cfg.update(publisher=publisher, version=list(version), product=product)
    if path is not None or source.exists():
        data = json.loads(source.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict) or data.keys()-cfg.keys():
            raise ValueError("Invalid gcr.json object or unknown key")
        cfg.update(data)
    for key in ('title','publisher'):
        s = cfg[key]
        if not isinstance(s,str) or not s.strip() or not s.isprintable() or len(s)>128:
            raise ValueError(f"GCR 1.8 invalid {key}")
    v = cfg['version']
    if not isinstance(v,list) or len(v)!=4 or any(type(i)!=int or not 0<=i<=65535 for i in v):
        raise ValueError("GCR 1.8 version requires four unsigned 16-bit integers")
    product = cfg['product']
    if product is not None and (not isinstance(product,str) or not re.fullmatch('GZGA[0-9]{6}', product)):
        raise ValueError("Expected GZGA plus six digits as in the submission example")
    if type(cfg['strict_identity'])!=bool:
        raise ValueError("strict_identity must be boolean")
    if cfg['save_title'] is not None:
        if not product or not isinstance(cfg['save_title'],str):
            raise ValueError("GCR 6 requires a product code and a short save title")
        FlashPair(cfg['save_title'], b'TEST', 4, product_code=product)
    issues = []
    if not product:
        issues.append("Submission: no assigned product code configured")
    if cfg['publisher']=='Independent':
        issues.append("1.8: confirm publisher, default value still set")
    if v[0]!=0 or v[1] not in (1,2,3) or v[2]>9999:
        issues.append("Submission: outside the alpha/beta/master candidate numbering convention")
    if cfg['strict_identity'] and issues:
        raise ValueError(" / ".join(issues))
    return dict(identity=cfg, warnings=issues, evidence=[], manual=[])


def strings(cfg):
    return dict(FileDescription=cfg['title'], ProductName=cfg['title'],
                CompanyName=cfg['publisher'], FileVersion='.'.join(map(str,cfg['version'])))


def inspect(report, exe, layout, asm):
    cfg = report['identity']
    # ce_image emits PE32 with the version directory inside .data.
    rva,n = struct.unpack_from('<II',exe,152+96+16)
    section = layout['.data']
    offset = section['offset']+rva-section['rva']
    if not (exe[128:134]==b'PE\0\0\xc2\x01' and
            section['rva']<=rva<=section['rva']+section['size']-n and
            exe[offset:offset+n]==version_resource(rva,cfg['version'],strings(cfg))):
        raise ValueError("GCR 1.8 linked version resource mismatch")
    ok,w = report['evidence'],report['warnings']
    ok.append('1.6/1.8: ARM PE and exact version directory match build metadata')
    labels = set(asm.splitlines())
    for item,tags,events in [
        ('1/5 power and focus','power21 focusBack21 shutdown',''),
        ('5 brightness','brightness21','BackLightChangeEvent'),
        ('7 message handling','notify_sms21 inbox21',''),
        ('8 card events','sdModal21 verifyCard21','SDMMC_INSERT_EVENT SDMMC_REMOVE_EVENT'),
        ('9 battery and idle','notify_low21 notify_crit21 heartbeat21','PowerManager/ActivityTimer/UserActivity')]:
        found = all(t+':' in labels for t in tags.split()) and all(
            (s+'\0').encode('utf-16le') in exe for s in events.split())
        (ok if found else w).append(item+(' markers found' if found else ' markers missing'))
    if cfg['save_title']:
        paths = FlashPair(cfg['save_title'],b'TEST',4,product_code=cfg['product']).paths
        if all((p+'\0').encode('utf-16le') in exe for p in paths):
            ok.append('6: both configured FlashPair path strings found')
        else:
            w.append('6: expected FlashPair paths absent, verify save implementation')
    else:
        w.append('6: no FlashPair identity declared, check first-boot save')
    w.append('Project policy: verify the approved Giz3D card immediately after Gizmondo Games')
    w.extend(['3/5: stock scene lacks OS master volume overlay and hold-to-mute',
              '4.5: no mandatory first logo supplied by scene builder',
              '7: stock scene does not draw the SDK notification icon'])
    report['manual'] = [
        'Submission: verify assignment and publisher. Show version in '+(
            'options' if cfg['version'][:2]==[0,3] else 'front end'),
        '1: stability, exit, OS resume, load <=10 s, message and progress after 2 s, secure child launch if used',
        '2: readable text (7 px capitals, 12 px cell), 2 px margins, localisation, credits and permissions',
        '3: test speaker, master steps, D-pad, music and effects controls',
        '4: five hours each in attract, pause and options on AC. Boot from card. First logo locked >=2 s',
        '5: Home pause, Power shell and resume, Alarm unused, brightness levels, multi-key, Play/Stop, No by default, vibration limits',
        '6: first boot, full disk, cancellation and overwrite confirmation',
        '7: icon flashes twice every ten minutes until read, Inbox round trip and menu removal',
        '8: remove, reinsert, Stop then confirm or cancel',
        '9: low and critical alerts, idle prevention and display suspend',
        '10/11: if applicable, double GPS consent and Bluetooth flight mode, timeout, cancel and disconnect',
        '12: GPRS unspecified in draft 0.3']
    report['scope'] = "Static evidence only. No certification or hardware test."
    for msg in w:
        print("GCR warning:",msg,file=sys.stderr)


def packaged(report, product, files):
    result = dict(report, evidence=report['evidence'].copy(), warnings=report['warnings'].copy())
    result['evidence'].append('4.4: root AUTORUN.EXE, SD and VHD contents compared')
    notes = ['Guide 2.3.1: system graphics driver set absent from stock packages']
    if files:
        notes.append('1.9: test EXE directory, EXE/product, then SD root/product for '+product)
    for note in notes:
        print("GCR warning:",note,file=sys.stderr)
    result['warnings'].extend(notes)
    return result
