"""Inspect returned bytes. This is not browser encoding sniffing or repair."""
from __future__ import annotations
import argparse,codecs,json,re
from pathlib import Path
from capture import read_json,read_bytes,safe_file,output_dir,dump,digest,capture_one,MAX_PAGES,accepted_state

ALLOWED={'utf-8','utf-8-sig','cp1252','iso8859-1','utf-16','utf-16-le','utf-16-be','utf-32','utf-32-le','utf-32-be','ascii'}
BOMS=[(codecs.BOM_UTF32_LE,'utf-32-le','utf-32'),(codecs.BOM_UTF32_BE,'utf-32-be','utf-32'),(codecs.BOM_UTF8,'utf-8','utf-8-sig'),(codecs.BOM_UTF16_LE,'utf-16-le','utf-16'),(codecs.BOM_UTF16_BE,'utf-16-be','utf-16')]

def canonical(label):
    try:
        result=codecs.lookup(label).name
    except LookupError:
        return None
    return result if result in ALLOWED else None

def inspect_bytes(data,declared=None,representation='returned-bytes'):
    bom=next(((name,decoder) for prefix,name,decoder in BOMS if data.startswith(prefix)),None)
    # The prefix scan handles ASCII-compatible HTML meta declarations only.
    labels=[]
    for tag in re.findall(rb'<meta\b[^>]{0,500}>',data[:4096],flags=re.I):
        found=re.search(rb'charset\s*=\s*[\x22\x27]?\s*([A-Za-z0-9_-]{1,40})',tag,flags=re.I)
        if found: labels.append(found.group(1).decode('ascii'))
    declarations=([declared] if declared else [])+labels
    signals=[canonical(x) for x in declarations]
    # UTF-8 is a diagnostic candidate, never a guessed original encoding.
    candidates=list(dict.fromkeys(['utf-8']+([bom[1]] if bom else [])+[x for x in signals if x]))
    decodes={}
    for encoding in candidates:
        try:
            text=data.decode(encoding,errors='strict')
            decodes[encoding]={'status':'pass','characters':len(text)}
        except UnicodeDecodeError as exc:
            decodes[encoding]={'status':'fail','byte_start':exc.start,'byte_end':exc.end,'reason':exc.reason}
    issues=[]; selected=None
    if not data: issues.append('empty body')
    if any(x is None for x in signals): issues.append('unknown or unsupported declared charset')
    normalized=set(signals)-{None}
    if len(normalized)>1: issues.append('declared charsets disagree')
    if bom and normalized and not all(x in ({'utf-8','utf-8-sig'} if bom[0]=='utf-8' else {bom[0],bom[1]}) for x in normalized):
        issues.append('BOM conflicts with declared charset')
    if representation=='sdk-inline-utf8':
        issues.append('inline SDK text was encoded as UTF-8; original byte encoding is unavailable')
    elif representation not in ('rawDataRef-returned-bytes','original-local-binary-fixture','returned-bytes'):
        issues.append('unknown byte representation')
    if not bom and not declarations: issues.append('no explicit encoding signal; UTF-8 success does not identify original encoding')
    if not issues:
        selected=bom[1] if bom else next(iter(normalized))
        if decodes.get(selected,{}).get('status')!='pass':
            issues.append('strict decoding failed for explicit encoding'); selected=None
    return {'status':'review' if issues else 'pass','bytes':len(data),'sha256':digest(data),
            'representation':representation,'bom':bom[0] if bom else None,'declared_charsets':declarations,
            'decodes':decodes,'selected_decoder':selected,'issues':issues,
            'scope':'returned bytes only; no proof of original network wire encoding'}

def run(manifest_path,outpath):
    manifest_path=Path(manifest_path); manifest=read_json(manifest_path); pages=manifest.get('pages')
    if not isinstance(pages,list) or not 1<=len(pages)<=MAX_PAGES: raise ValueError('provide 1 to 10 byte observations')
    reports=[]
    for page in pages:
        result={'id':page.get('id'),'url':page.get('url'),'status':'review','issues':[]}
        if not accepted_state(page.get('task_status'),page.get('success'),page.get('http_status'),page.get('truncated')):
            result['issues']=['failed, unknown, or truncated capture; decoding withheld']
        else:
            try:
                body=read_bytes(safe_file(manifest_path.parent,page['bytes_file']))
                result.update(inspect_bytes(body,page.get('declared_charset'),page.get('representation','unknown')))
            except (OSError,KeyError,ValueError) as exc: result['issues']=[str(exc)]
        reports.append(result)
    summary={'pages':len(reports),'passed':sum(p['status']=='pass' for p in reports),'review':sum(p['status']!='pass' for p in reports)}
    report={'origin':manifest.get('origin','unspecified'),'summary':summary,'status':'review' if summary['review'] else 'pass','pages':reports}
    out=output_dir(outpath); dump(out/'report.json',report)
    (out/'report.md').write_text('# Returned-byte encoding report\n\nStatus: '+report['status']+'\n\n'+json.dumps(summary,sort_keys=True)+'\n\nNo source files were decoded in place or repaired.\n',encoding='utf-8')
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__); s=p.add_subparsers(dest='command',required=True)
    for cmd in ('diagnose','demo'):
        x=s.add_parser(cmd); x.add_argument('--manifest',default='fixtures/manifest.json'); x.add_argument('--out',required=True)
    x=s.add_parser('collect'); x.add_argument('--url',required=True); x.add_argument('--declared-charset'); x.add_argument('--out',required=True)
    a=p.parse_args()
    if a.command=='collect':
        r=capture_one(a.url,a.out,['rawData'])
        page={k:r.get(k) for k in ('url','task_status','success','http_status','truncated','representation')}
        page.update(id=r.get('task_id'),bytes_file='page.bin',declared_charset=a.declared_charset)
        dump(Path(a.out)/'manifest.json',{'origin':'nstdata-collection','pages':[page]})
        print(r['status']); return 0 if r['status']=='accepted-observation' else 2
    r=run(a.manifest,a.out); print(json.dumps(r['summary'],sort_keys=True)); return 0 if a.command=='demo' or r['status']=='pass' else 2
if __name__=='__main__': raise SystemExit(main())
