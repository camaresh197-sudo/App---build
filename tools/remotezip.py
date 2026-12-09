"""List or extract members of a remote zip with HTTP range requests (no full download).
Usage: remotezip.py URL list [SUBSTR] | remotezip.py URL get MEMBER OUTFILE"""
import io, sys, zipfile, urllib.request
class HTTPFile(io.RawIOBase):
    def __init__(self, url):
        self.url, self.pos = url, 0
        r = urllib.request.urlopen(urllib.request.Request(url, method="HEAD")); self.size = int(r.headers["Content-Length"])
    def seekable(self): return True
    def readable(self): return True
    def tell(self): return self.pos
    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off; return self.pos
    def readinto(self, b):
        if self.pos >= self.size: return 0
        end = min(self.size, self.pos + len(b)) - 1
        data = urllib.request.urlopen(urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-{end}"})).read()
        b[:len(data)] = data; self.pos += len(data); return len(data)
z = zipfile.ZipFile(io.BufferedReader(HTTPFile(sys.argv[1]), buffer_size=1 << 20))
if sys.argv[2] == "list":
    for i in z.infolist():
        if len(sys.argv) < 4 or sys.argv[3] in i.filename: print(i.filename, i.file_size)
else:
    open(sys.argv[4], "wb").write(z.read(sys.argv[3])); print("wrote", sys.argv[4])
