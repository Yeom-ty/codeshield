"""Conservative support for normal UTF-8 human filenames; no shell interpretation."""
import unicodedata
def supported_path(p):
 if not isinstance(p,str):return False
 try:n=len(p.encode('utf-8','strict'))
 except UnicodeError:return False
 if not 1<=n<=240:return False
 parts=p.split('/')
 return all(s and s not in ('.','..') and s.casefold()!='.git' and s==s.strip(' ') and all(c in ' _.-' or unicodedata.category(c)[0] in ('L','M','N') for c in s) for s in parts)
