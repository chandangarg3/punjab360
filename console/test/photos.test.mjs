// Synthetic, offline card and minimal baseline JPEG. No original photographs or network.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {memory} from './fixture.mjs';
import {imageErrors,stripJpeg,publicImage,imageSource} from '../public/photos.mjs';
import {photo,validateImage,transferImage,expirePhotos} from '../src/photos.mjs';

const segment=(code,...bytes)=>[255,code,0,bytes.length+2,...bytes];
const component=[1,17,0,2,17,0,3,17,0];
const jpeg=Uint8Array.from([255,216,...segment(219,0,...Array(64).fill(1)),
  ...segment(192,8,0,8,0,8,3,...component),
  ...[0,16].flatMap(n=>segment(196,n,1,...Array(16).fill(0))),
  ...segment(218,3,1,0,2,0,3,0,0,63,0),3,255,217]);
const unsafe=Uint8Array.from([255,216,...segment(225,...new TextEncoder().encode('Exif\0\0GPS synthetic')),
  ...segment(254,65,66),...jpeg.slice(2)]);
function setup(){
  const db=memory();
  if(!db.store.prepare("SELECT name FROM sqlite_master WHERE name='photos'").get())
    db.store.exec(readFileSync('migrations/0003_photos.sql','utf8'));
  return db;
}
const meta={width:8,height:8,src:await imageSource(jpeg),credit:'Example',permission:'Illustrative permission',
  label:'own',alt:['Fictional map','ਕਲਪਨਾਤਮਕ ਨਕਸ਼ਾ'],person:true,consent:true};

test('remove EXIF, GPS and comments, reject unsanitized transport and invalid bytes',async()=>{
  assert.deepEqual(stripJpeg(unsafe).bytes,jpeg);
  assert.throws(()=>stripJpeg(Uint8Array.from([...jpeg,0])));
  assert.throws(()=>stripJpeg(new Uint8Array([1,2,3])));
  const db=setup();
  await assert.rejects(photo(db,{issue:9,data:Buffer.from(unsafe).toString('base64')}),{status:422});
  assert.equal(db.store.prepare('SELECT COUNT(*) AS n FROM photos').get().n,0);
});
test('rights, bilingual descriptions and private-person consent required',()=>{
  assert.deepEqual(imageErrors(meta),[]);
  for(const patch of [{consent:false},{label:'other'},{credit:''},{permission:''},{alt:['Fictional','']},{src:'https://example.invalid/feed'}])
    assert.ok(imageErrors({...meta,...patch}).length);
  assert.equal('consent' in publicImage(meta),false);
  assert.equal('person' in publicImage(meta),false);
});
test('private photo transfer binds issue, hash and expiry. Repeated uploads do not duplicate activity',async()=>{
  const db=setup(),issue=19,data=Buffer.from(jpeg).toString('base64');
  const {image}=await photo(db,{issue,data});
  await photo(db,{issue,data});
  assert.equal(image.src,meta.src);
  assert.equal((await photo(db,{issue,src:meta.src})).data,data);
  await assert.rejects(photo(db,{issue:20,src:meta.src}),{status:410});
  await assert.rejects(validateImage(db,issue,{...meta,consent:false}),{status:422});
  await assert.rejects(validateImage(db,issue,{...meta,width:1600}),{status:422});
  const api=async(path,{body},method)=>{
    assert.equal(path,'/issues/19/comments');
    assert.equal(method,'POST');
    assert.ok(body.includes(data) && !body.includes(meta.permission));
    return {id:42,body};
  };
  assert.deepEqual(await transferImage(api,db,{issue,image:meta}),[42]);
  const rows=db.store.prepare('SELECT digest FROM photo_log').all();
  assert.equal(rows.length,1);
  assert.equal(rows[0].digest,meta.src.slice(14,-4));
  assert.throws(()=>db.store.exec('DELETE FROM photo_log'));
  db.store.exec('UPDATE photos SET expires=1');
  await assert.rejects(validateImage(db,issue,meta),{status:410});
  await expirePhotos(db);
  assert.equal(db.store.prepare('SELECT COUNT(*) AS n FROM photos').get().n,0);
});
