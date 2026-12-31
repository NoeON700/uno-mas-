#!/usr/bin/env python3
"""Qué otras secciones usan lo que cambiaste.  Uso: python3 notas/revisar.py [archivos]
Sin argumentos revisa lo modificado según git. Es una pista por nombres e imports, no sustituye las pruebas."""
import os, re, sys, glob, subprocess
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXT = ('.ts', '.tsx', '.js', '.jsx', '.kt', '.gd', '.py')

def git(*a):
    return subprocess.run(['git', '-C', RAIZ, '-c', 'core.quotepath=off', *a], capture_output=True, text=True).stdout.splitlines()

def leer(f):
    p = os.path.join(RAIZ, f)
    if os.path.islink(p) or not os.path.isfile(p) or os.path.getsize(p) > 400_000:
        return ''
    return open(p, errors='ignore').read()

def secciones():
    s = {}
    for n in glob.glob(os.path.join(RAIZ, 'notas', '*', '*.md')):
        nombre = os.path.relpath(n, os.path.join(RAIZ, 'notas'))[:-3]
        for l in open(n).read().splitlines()[1:]:
            if not l or l.startswith(('Ojo', 'Conecta', 'Pendiente')):
                continue
            ruta = l.split(' (')[0].split(': ')[0]
            for p in glob.glob(os.path.join(RAIZ, ruta.replace('$', '[$]'))):
                rel = os.path.relpath(p, RAIZ)
                for f in (git('ls-files', '--', ':(literal)' + rel) if os.path.isdir(p) else [rel]):
                    s.setdefault(f, set()).add(nombre)
    return s

def usos():
    """archivo -> archivos que lo usan"""
    archivos = [f for f in git('ls-files', '--cached', '--others', '--exclude-standard')
                if f.endswith(EXT) and not f.startswith('notas/') and '.test.' not in f and '.gen.' not in f]
    texto = {f: leer(f) for f in archivos}
    u = {f: set() for f in archivos}
    define = {}
    for f, t in texto.items():
        if f.endswith(('.ts', '.tsx', '.js', '.jsx')):
            for spec in re.findall(r'''(?:from|import|require)\s*\(?\s*["']((?:@/|\.)[^"']+)["']''', t):
                base = 'src/' + spec[2:] if spec.startswith('@/') else os.path.normpath(os.path.join(os.path.dirname(f), spec))
                for c in [base] + [base + e for e in EXT] + [base + '/index' + e for e in EXT]:
                    if c in u:
                        u[c].add(f)
                        break
        # sin imports: nombres globales o clases
        if f.endswith(('.js', '.kt', '.gd')) and not re.search(r'^\s*(import .* from|export )', t, re.M):
            pat = r'(?:^(?:const|let|var|function|class) +|\b(?:window|globalThis|root)\.|^(?:data |sealed |enum |abstract |open )?(?:class|object|interface) +|^class_name +)([A-Z]\w{3,})'
            for nombre in re.findall(pat, t, re.M):
                define.setdefault(nombre, set()).add(f)
        if f.endswith('.gd'):
            for spec in re.findall(r'res://([^"\']+\.gd)', t):
                for c in u:
                    if c.endswith(spec):
                        u[c].add(f)
    for nombre, donde in define.items():
        if len(donde) == 1:
            origen = next(iter(donde))
            for f, t in texto.items():
                if f != origen and f.rsplit('.', 1)[-1] == origen.rsplit('.', 1)[-1] and re.search(r'\b%s\b' % nombre, t):
                    u[origen].add(f)
    return u

def afectadas(cambiados, s, u):
    out = {}
    for c in cambiados:
        for f in u.get(c, ()):
            for sec in s.get(f, set()) - s.get(c, set()):
                out.setdefault(sec, set()).add((f, c))
    return out

if __name__ == '__main__':
    cambiados = sys.argv[1:] or git('diff', '--name-only', 'HEAD') + git('ls-files', '--others', '--exclude-standard')
    res = afectadas(cambiados, secciones(), usos())
    if not res:
        print('No se detectaron otras secciones afectadas.')
    for sec, pares in sorted(res.items()):
        print(f'Revisa {sec}:')
        for f, c in sorted(pares)[:5]:
            print(f'  {f} usa {c}')
