import {check,sql,now,throttle} from './common.mjs';
import {imageErrors,stripJpeg,imageSource,maxBytes,sourcePattern} from '../public/photos.mjs';

export const expirePhotos=db=>sql(db,'DELETE FROM photos WHERE expires<=?',now()).run();
async function stored(db,issue,src){
  check(typeof src==='string' && sourcePattern.test(src),422);
  const row=await sql(db,'SELECT width,height,data FROM photos WHERE issue=? AND src=? AND expires>?',issue,src,now()).first();
  check(row,410,'expired');
  return row;
}
async function validate(data){
  check(typeof data==='string'&&data.length<=4*maxBytes/3&&data.length%4===0,422);
  let raw,jpeg;
  try{
    raw=Uint8Array.from(atob(data),c=>c.charCodeAt(0));
    jpeg=stripJpeg(raw);
  }catch{check(false,422)}
  // Require prior client-side stripping. Never persist the original upload.
  check(jpeg.bytes.length===raw.length,422);
  return {src:await imageSource(raw),width:jpeg.width,height:jpeg.height};
}
// The caller authenticates the signed installation request and checks the open bot issue.
export async function photo(db,{issue,src,data}){
  check(Number.isSafeInteger(issue)&&issue>0,422);
  if(data===undefined)return {data:(await stored(db,issue,src)).data};
  await throttle(db,'photo',12,60);
  const image=await validate(data);
  await expirePhotos(db);
  await sql(db,'INSERT OR IGNORE INTO photos(issue,src,data,width,height,expires) SELECT ?,?,?,?,?,? WHERE (SELECT COUNT(*) FROM photos)<128',
    issue,image.src,data,image.width,image.height,now()+172800).run();
  check(await sql(db,'SELECT issue FROM photos WHERE issue=? AND src=?',issue,image.src).first(),429,'limit');
  return {image};
}
export async function validateImage(db,issue,image){
  if(image==null)return null;
  check(!imageErrors(image).length,422);
  const row=await stored(db,issue,image.src);
  check(row.width===image.width&&row.height===image.height,422);
  return row.data;
}
// Only after explicit approval, send stripped bytes to the private release desk.
// The signed claim identifies exact comment IDs. No rights text or notes travel here.
export async function transferImage(api,db,card){
  if(!card.image)return [];
  const data=await validateImage(db,card.issue,card.image);
  const current=await validate(data);
  check(current.src===card.image.src,409);
  const ids=[],size=60000,path='/issues/'+card.issue+'/comments';
  for(let offset=0;offset<data.length;offset+=size){
    const body='<!-- tpi-photo:'+current.src.slice(14,-4)+':'+ids.length+':'+data.slice(offset,offset+size)+' -->';
    const result=await api(path,{body},'POST');
    check(result?.body===body && Number.isSafeInteger(result.id) && result.id>0 && !ids.includes(result.id),503,'unavailable');
    ids.push(result.id);
  }
  return ids;
}
