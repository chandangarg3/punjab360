"""Fictional image release and rollback. No original photos, credentials or network."""
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import photos


def block(code,payload):
    return bytes([255,code,0,len(payload)+2])+bytes(payload)


def sample():
    return (bytes([255,216])+block(219,[0]+[1]*64)+block(192,[8,0,8,0,8,3,1,17,0,2,17,0,3,17,0])
            +block(196,[0,1]+[0]*16)+block(196,[16,1]+[0]*16)+block(218,[3,1,0,2,0,3,0,0,63,0])+bytes([3,255,217]))


class FictionalInbox:
    env={"GITHUB_REPOSITORY":"fiction/example"}
    deleted=False

    def api(self,path,method="GET"):
        if path!="/issues/comments/12":
            raise AssertionError("Unexpected private request")
        if method=="DELETE":
            self.deleted=True
            return
        jpeg=sample()
        return dict(id=12,user=dict(id=photos.OWNER_ID),
                    issue_url="https://api.github.com/repos/fiction/example/issues/4",
                    body=f"<!-- tpi-photo:{sha256(jpeg).hexdigest()}:0:{b64encode(jpeg).decode()} -->")


class FictionalPhotos(unittest.TestCase):
    def setUp(self):
        self.inbox=FictionalInbox()
        self.image=dict(src="assets/editor-"+sha256(sample()).hexdigest()+".jpg",width=8,height=8,
                        label="own",credit="Example",permission="Fictional permission",
                        alt=["Fictional image","ਕਲਪਨਾਤਮਕ ਤਸਵੀਰ"],person=True,consent=True)
        self.sig=dict(issue=4,photos=[12])

    def test_static_export_and_removal(self):
        card={}
        payload=photos.load(self.inbox,self.sig,{"image":self.image},card)
        self.assertNotIn("consent",card["image"])
        self.assertNotIn("person",card["image"])
        with TemporaryDirectory() as folder:
            root=Path(folder)
            (root/"dist").mkdir()
            manifest={"files":{}}
            photos.write(root,manifest,card,payload)
            photos.prune(root,manifest,[card])
            path=root/"dist"/self.image["src"]
            self.assertEqual(path.read_bytes(),sample())
            photos.prune(root,manifest,[])
            self.assertFalse(path.exists())
            self.assertFalse(manifest["files"])
        photos.cleanup(self.inbox,self.sig)
        self.assertTrue(self.inbox.deleted)

    def test_integrity_and_required_fields(self):
        for field in self.image:
            image=self.image.copy()
            del image[field]
            with self.assertRaises(ValueError):
                photos.metadata(image)
        for attr in [dict(consent=False),dict(width=7),dict(src="assets/editor-"+"0"*64+".jpg")]:
            with self.assertRaises(ValueError):
                photos.load(self.inbox,self.sig,{"image":self.image|attr},{})
        with self.assertRaises(ValueError):
            photos.load(self.inbox,dict(issue=7,photos=[12]),{"image":self.image},{})
        with self.assertRaises(ValueError):
            photos.check_jpeg(sample()[:2]+block(225,b"Exif\0\0GPS synthetic")+sample()[2:])
