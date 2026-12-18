// Shared validation. Only explicitly selected local files reach the canvas.
export const maxBytes=300*1024;
export const labels={own:['Own photo','ਆਪਣੀ ਤਸਵੀਰ'],archive:['Archive','ਪੁਰਾਲੇਖ'],ai:['AI illustration','ਏਆਈ ਚਿੱਤਰ'],licensed:['Licensed','ਲਾਇਸੈਂਸ ਅਧੀਨ']};
const validText=(s,n)=>typeof s==='string' && !!s.trim() && s.trim()===s &&
  Array.from(s).length<=n && !/[<>\x00-\x1f\x7f@]/.test(s);
export const sourcePattern=/^assets\/editor-[a-f0-9]{64}\.jpg$/;
export function imageErrors(v){
  if(v==null)return [];
  const errors=[];
  if(!sourcePattern.test(v.src)||typeof v.src!=='string'||![v.width,v.height].every(n=>Number.isInteger(n)&&n>0&&n<=1600))
    errors.push('Choose a valid photograph.');
  if(!Object.hasOwn(labels,v.label)||typeof v.label!=='string')errors.push('Select the image label.');
  if(!validText(v.credit,120)||!validText(v.permission,300))
    errors.push('Include a short credit and public licence or permission note. Omit email addresses.');
  if(!Array.isArray(v.alt)||v.alt.length!==2||!v.alt.every(x=>validText(x,240))||
     !/[a-z]/i.test(v.alt[0])||!/[਀-੿]/.test(v.alt[1]))errors.push('Describe the image in English and Punjabi.');
  if(typeof v.person!=='boolean'||typeof v.consent!=='boolean'||(v.label==='own'&&v.person&&!v.consent))
    errors.push('Confirm consent for an identifiable private person or minor in an own photo.');
  return errors;
}
export function publicImage({src,width,height,label,credit,permission,alt}){
  return {src,width,height,label,credit,permission,alt};
}
export function stripJpeg(data){
  // Only one baseline JPEG scan is accepted. Discard all APP blocks (including
  // EXIF, GPS, thumbnails, XMP, ICC and IPTC), comments and no other segments.
  const fail=()=>{throw Error('invalid')};
  if(data.length>maxBytes||data[0]!==255||data[1]!==216)fail();
  const out=new Uint8Array(data.length);
  out.set(data.subarray(0,2));
  let p=2,w=2,width,height,quant=false,huffman=false;
  while(p+4<=data.length){
    if(data[p]!==255)fail();
    const code=data[p+1],length=data[p+2]*256+data[p+3],end=p+2+length;
    if(length<2||end>data.length)fail();
    if(code===254||(code>=224&&code<=239)){p=end;continue}
    if(code===192){
      if(width||length!==17||data[p+4]!==8||data[p+9]!==3)fail();
      height=data[p+5]*256+data[p+6];width=data[p+7]*256+data[p+8];
      if(!height||!width||Math.max(height,width)>1600)fail();
    }else if(code===219)quant=true;
    else if(code===196)huffman=true;
    else if(code===218){
      if(!quant||!huffman||!width||length!==12||data[p+4]!==3||end+2>=data.length)fail();
      for(let i=end;i<data.length;i++){
        if(data[i]!==255)continue;
        const marker=data[++i];
        if(marker===0||marker>=208&&marker<=215)continue;
        if(marker!==217||i!==data.length-1)fail();
        out.set(data.subarray(p),w);
        return {bytes:out.slice(0,w+data.length-p),width,height};
      }
      fail();
    }else if(code!==221)fail();
    out.set(data.subarray(p,end),w);w+=end-p;p=end;
  }
  fail();
}
export async function preparePhoto(file){
  if(!(file instanceof File)||file.size>25000000||!/^image\/(jpeg|png|webp|heic|heif)$/.test(file.type))throw Error('invalid');
  const bitmap=await createImageBitmap(file,{imageOrientation:'from-image'});
  const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d',{alpha:false});
  try{
    for(const limit of [1600,1280,960]){
      const scale=Math.min(1,limit/Math.max(bitmap.width,bitmap.height));
      canvas.width=Math.max(1,Math.round(bitmap.width*scale));
      canvas.height=Math.max(1,Math.round(bitmap.height*scale));
      ctx.fillStyle='#fff';ctx.fillRect(0,0,canvas.width,canvas.height);
      ctx.drawImage(bitmap,0,0,canvas.width,canvas.height);
      for(const quality of [.86,.73,.58]){
        const blob=await new Promise(ok=>canvas.toBlob(ok,'image/jpeg',quality));
        if(blob && blob.size<=maxBytes)return stripJpeg(new Uint8Array(await blob.arrayBuffer()));
      }
    }
    throw Error('invalid');
  }finally{bitmap.close();canvas.width=canvas.height=0}
}
export async function imageSource(bytes){
  const hash=await crypto.subtle.digest('SHA-256',bytes);
  return 'assets/editor-'+Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join('')+'.jpg';
}
const node=(name,text='')=>{const n=document.createElement(name);n.textContent=text;return n};
function encodePhoto(bytes){
  let s='';
  for(let i=0;i<bytes.length;i+=8192)s+=String.fromCharCode(...bytes.subarray(i,i+8192));
  return btoa(s);
}
export function photoPanel({host,request,act,change}){
  const root=node('article'),details=node('details'),fields=node('div'),status=node('p'),img=node('img');
  status.setAttribute('role','status');
  img.alt='Selected photograph';img.hidden=true;img.width=256;
  root.append(details);host.append(root);
  details.append(node('summary','Image · optional'),node('p','Camera or gallery only. The app removes location and other metadata before upload.'));
  const input=(title,type='text',limit=240)=>{
    const label=node('label',title),f=node(type==='select'?'select':'input');
    if(type!=='select')f.type=type;
    if(type==='text')f.maxLength=limit;
    if(type==='checkbox'){label.className='tick';label.prepend(f)}
    else label.append(f);
    (type==='file'?details:fields).append(label);
    return f;
  };
  const camera=input('Camera','file'),gallery=input('Photo library','file');
  camera.setAttribute('capture','environment');
  camera.accept=gallery.accept='image/jpeg,image/png,image/webp,image/heic,image/heif';
  const label=input('Image label','select');
  for(const key of ['',...Object.keys(labels)])label.add(new Option(key?labels[key][0]:'Choose a label',key));
  const credit=input('Published credit','text',120),permission=input('Public licence, permission note or link','text',300);
  const en=input('English image description'),pa=input('ਤਸਵੀਰ ਦਾ ਵੇਰਵਾ');
  pa.lang='pa';
  const person=input('An identifiable private person or minor is shown','checkbox');
  const consent=input('I have the required consent','checkbox');
  const remove=node('button','Remove image');
  remove.type='button';fields.append(remove);fields.hidden=true;
  details.append(status,img,fields);
  let current=null,issue,url='',version=0,loading=false;
  function release(){
    version++;loading=false;current=null;
    if(url)URL.revokeObjectURL(url);
    url='';img.removeAttribute('src');img.hidden=fields.hidden=true;
    for(const f of [camera,gallery,en,pa,credit,permission,label])f.value='';
    person.checked=consent.checked=false;status.textContent='';
  }
  function clear(){release();issue=null;details.open=false}
  function display(bytes){
    url=URL.createObjectURL(new Blob([bytes],{type:'image/jpeg'}));
    img.src=url;img.hidden=false;
    status.textContent='Private preview · '+current.width+' × '+current.height;
  }
  function show(c){
    clear();issue=c.issue;
    if(!c.image)return;
    current=c.image;details.open=true;fields.hidden=false;
    ({label:label.value,credit:credit.value,permission:permission.value,person:person.checked,consent:consent.checked}=current);
    [en.value,pa.value]=current.alt;
    const v=version;
    status.textContent='Checking private preview…';loading=true;
    request('photo',{issue,src:current.src}).then(async r=>{
      const bytes=Uint8Array.from(atob(r.data),ch=>ch.charCodeAt(0));
      const src=await imageSource(bytes);
      if(v!==version)return;
      if(src!==current.src)throw Error();
      display(bytes);
    }).catch(()=>{if(v===version)status.textContent='Preview unavailable. Reload or replace the image.'})
      .finally(()=>{if(v===version){loading=false;change()}});
  }
  function value(){
    if(!current)return null;
    // Match the sorted keys on the saved revision for the form's dirty check.
    return {alt:[en.value.trim(),pa.value.trim()],consent:consent.checked,credit:credit.value.trim(),
      height:current.height,label:label.value,permission:permission.value.trim(),person:person.checked,
      src:current.src,width:current.width};
  }
  function select(file){
    if(!file||!issue||loading)return;
    const v=version;
    act(async()=>{
      loading=true;status.textContent='Preparing private preview…';
      try{
        const {bytes}=await preparePhoto(file);
        if(version!==v)return;
        const result=await request('photo',{issue,data:encodePhoto(bytes)});
        if(version!==v)return;
        release();current=result.image;fields.hidden=false;display(bytes);
      }catch(e){
        if(version!==v)return;
        status.textContent='Image upload failed. Try a smaller JPEG or PNG.';
        if(!['invalid','unavailable','limit','TypeError','TimeoutError'].includes(e.message)&&e.name==='Error')throw e;
      }finally{
        camera.value=gallery.value='';
        if(issue){loading=false;change()}
      }
    });
  }
  remove.onclick=()=>{release();change()};
  for(const f of [camera,gallery])f.onchange=()=>select(f.files[0]);
  fields.oninput=()=>{consent.checked=person.checked&&consent.checked;change()};
  function preview(box,i){
    if(!url||!current)return;
    const v=value(),figure=node('figure'),photo=node('img');
    photo.src=url;photo.alt=v.alt[i];photo.width=240;
    figure.append(photo,node('figcaption',[labels[v.label][i],v.credit,v.permission].join(' · ')));
    box.append(figure);
  }
  return {clear,show,value,preview,ready:()=>!loading&&(!current||!!url)};
}
