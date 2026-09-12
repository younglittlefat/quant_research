"""Local, geometry-bounded numeric-cell OCR; output is unqualified source evidence."""
from pathlib import Path
import argparse,hashlib,json,re,subprocess,time
import numpy as np
from PIL import Image,ImageOps
import pdfplumber

TESS=Path('C:/Program Files/Tesseract-OCR/tesseract.exe')


def grouped(values,gap=3):
    groups=[]
    for v in values:
        if groups and v-groups[-1][-1]<=gap:groups[-1].append(v)
        else:groups.append([v])
    return [int(round(sum(g)/len(g))) for g in groups]


def grid(image):
    a=np.asarray(image.convert('L'));height,width=a.shape;dark=a<210;lines=[]
    for y in range(int(height*.07),int(height*.6)):
        r=dark[y];edges=np.diff(np.r_[False,r,False].astype(np.int8));starts=np.flatnonzero(edges==1);ends=np.flatnonzero(edges==-1)
        if not len(starts):continue
        idx=int(np.argmax(ends-starts));length=int(ends[idx]-starts[idx])
        if width*.4<=length<=width*.9:lines.append((y,int(starts[idx]),int(ends[idx])))
    ys=grouped([r[0] for r in lines]);clusters=[]
    for y in ys:
        if clusters and y-clusters[-1][-1]<height*.06:clusters[-1].append(y)
        else:clusters.append([y])
    eligible=[g for g in clusters if len(g)==13]
    if len(eligible)!=1:return {'status':'ambiguous_grid','horizontal_candidates':ys,'cluster_sizes':list(map(len,clusters))}
    ys=eligible[0];top,bottom=ys[2],ys[-1];vertical=np.flatnonzero(dark[top+3:bottom-2].mean(axis=0)>.85)
    xs=grouped(vertical.tolist());xs=[x for x in xs if width*.05<x<width*.95]
    spans=[r for r in lines if ys[0]<=r[0]<=ys[-1] and r[2]-r[1]>width*.5]
    if spans:
        outer=[int(round(np.median([r[1] for r in spans]))),int(round(np.median([r[2] for r in spans])))]
        xs=grouped(sorted(set(xs+outer)),gap=5)
    if len(xs)!=5:return {'status':'ambiguous_grid','horizontal_lines':ys,'vertical_lines':xs}
    return {'status':'grid_found','horizontal_lines':ys,'vertical_lines':xs,'image_size':[width,height],'numeric_rows':10,'numeric_columns':3}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('image');parser.add_argument('out');parser.add_argument('--pdf');parser.add_argument('--page',type=int,default=4);args=parser.parse_args();out=Path(args.out);out.mkdir(parents=True,exist_ok=False)
    image=Image.open(args.image).convert('RGB');geometry=grid(image);write=lambda name,data:(out/name).write_text(json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2),encoding='utf-8')
    write('geometry.json',geometry)
    if geometry['status']!='grid_found':write('result.json',{'geometry':geometry,'cells':[],'source_ready_for_development':False});print(json.dumps({'status':geometry['status']}));return
    xs=geometry['vertical_lines'];ys=geometry['horizontal_lines'];cells=[];begun=time.perf_counter();labels=[]
    document=pdfplumber.open(args.pdf) if args.pdf else None;pdfpage=document.pages[args.page-1] if document else None
    def geometric_text(box):
        if pdfpage is None:return None
        x0,y0,x1,y1=box;scale_x=pdfpage.width/image.width;scale_y=pdfpage.height/image.height
        return pdfpage.crop((x0*scale_x,y0*scale_y,x1*scale_x,y1*scale_y)).extract_text() or ''
    image.crop((xs[0]-5,ys[0]-5,xs[-1]+5,ys[-1]+5)).save(out/'table.png')
    for row in range(10):
        label_box=[xs[0]+3,ys[row+2]+3,xs[1]-2,ys[row+3]-2]
        labels.append({'row':row,'box':label_box,'pdfplumber_text':geometric_text(label_box)})
        for col in range(3):
            box=[xs[col+1]+4,ys[row+2]+4,xs[col+2]-3,ys[row+3]-3];crop=image.crop(box)
            crop=ImageOps.expand(crop.resize((crop.width*2,crop.height*2)),border=20,fill='white');name=f'r{row:02}-c{col}'
            crop.save(out/(name+'.png'));prefix=out/name
            command=[str(TESS),str(out/(name+'.png')),str(prefix),'-l','eng','--psm','7','-c','tessedit_char_whitelist=0123456789.%()','txt']
            p=subprocess.run(command,capture_output=True,timeout=20);(out/(name+'-stderr.txt')).write_bytes(p.stderr)
            raw=(out/(name+'.txt')).read_text(encoding='utf-8') if (out/(name+'.txt')).exists() else '';compact=re.sub(r'\s+','',raw)
            match=re.fullmatch(r'(\d+)(?:\((\d+(?:\.\d+)?)%\))?',compact) if p.returncode==0 else None
            alternative=None
            if match is None and p.returncode==0:
                alternative_prefix=out/(name+'-psm13');alternative_command=command.copy();alternative_command[2]=str(alternative_prefix);alternative_command[6]='13'
                second=subprocess.run(alternative_command,capture_output=True,timeout=20);(out/(name+'-psm13-stderr.txt')).write_bytes(second.stderr)
                alternate_raw=alternative_prefix.with_suffix('.txt').read_text(encoding='utf-8') if alternative_prefix.with_suffix('.txt').exists() else ''
                alternate_match=re.fullmatch(r'(\d+)(?:\((\d+(?:\.\d+)?)%\))?',re.sub(r'\s+','',alternate_raw)) if second.returncode==0 else None
                alternative={'raw_text':alternate_raw,'returncode':second.returncode,'parsed':{'count':int(alternate_match[1]),'printed_percent':alternate_match[2]} if alternate_match else None}
            cells.append({'row':row,'column':col,'box':box,'crop_file':name+'.png','raw_text':raw,'pdfplumber_text':geometric_text(box),'returncode':p.returncode,
                'parsed':{'count':int(match[1]),'printed_percent':match[2]} if match else None,'fallback_psm13':alternative,'source_ready_for_development':False})
    if document:document.close()
    result={'geometry':geometry,'cells':cells,'row_labels':labels,'all_cells_syntactically_parsed':all(c['parsed'] is not None for c in cells),'elapsed_seconds':time.perf_counter()-begun,
        'OCR_engine':'Tesseract5.4.0 eng psm7 per numeric cell','source_ready_for_development':False,'human_review_required':True}
    write('result.json',result);print(json.dumps({'status':'read','cells':len(cells),'syntactically_parsed':sum(c['parsed'] is not None for c in cells)}))


if __name__=='__main__':main()
