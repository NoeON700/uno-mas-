#!/usr/bin/env python3
"""Atajos para IAs (gastan pocos tokens).   python3 notas/h.py <letra> ...
c "1200*3+15%"            calcular (15% = 0.15)
b palabra                 buscar sección en MAPA.md
r [archivos]              qué otras secciones revisar
p                         ver plantillas
p nombre destino k=v      insertar plantilla (cambia {{k}} por v; no sobrescribe)
g nombre archivo          guardar un archivo como plantilla"""
import ast, glob, os, re, subprocess, sys
from decimal import Decimal, DivisionByZero, InvalidOperation
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARPETA = os.path.join(RAIZ, 'notas', '.plantillas')

def fin(msg):
    sys.exit('Error: ' + msg)

def calcular(texto):
    texto = re.sub(r'(\d+(?:\.\d+)?)%(?!\s*[\d(.])', r'(\1/100)', texto)
    funcs = {'sum': lambda *a: sum(a), 'min': min, 'max': max, 'round': lambda x, n=0: round(x, int(n)), 'abs': abs}
    ops = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b,
           ast.Div: lambda a, b: a / b, ast.FloorDiv: lambda a, b: a // b, ast.Mod: lambda a, b: a % b}
    def v(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return Decimal(str(n.value))
        if isinstance(n, ast.BinOp) and type(n.op) in ops:
            return ops[type(n.op)](v(n.left), v(n.right))
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Pow):
            a, b = v(n.left), v(n.right)
            if abs(b) > 1000: fin('exponente demasiado grande')
            return a ** b
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.UAdd, ast.USub)):
            return v(n.operand) if isinstance(n.op, ast.UAdd) else -v(n.operand)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in funcs and not n.keywords:
            return funcs[n.func.id](*[v(a) for a in n.args])
        fin('solo números, + - * / // % ** ( ) sum min max round abs')
    try:
        r = v(ast.parse(texto, mode='eval').body)
    except (SyntaxError, TypeError, ValueError, ZeroDivisionError, DivisionByZero, InvalidOperation):
        fin('cuenta inválida (usa punto decimal y sin comas de miles)')
    s = format(r, 'f')
    return s.rstrip('0').rstrip('.') if '.' in s else s

def dentro(ruta):
    p = os.path.realpath(os.path.join(os.getcwd(), ruta))
    if not p.startswith(os.path.realpath(RAIZ) + os.sep): fin('la ruta debe estar dentro del proyecto')
    return p

def plantillas():
    """nombre -> ruta. Primero este proyecto, luego proyectos vecinos ya clonados."""
    out = {}
    carpetas = [CARPETA] + sorted(glob.glob(os.path.join(os.path.dirname(RAIZ), '*', 'notas', '.plantillas')))
    for c in carpetas:
        if os.path.isdir(c):
            for n in sorted(os.listdir(c)):
                p = os.path.join(c, n)
                if os.path.isfile(p) and not os.path.islink(p): out.setdefault(n, p)
    return out

def nombre_ok(n):
    if not re.fullmatch(r'\w[\w.-]*', n): fin('nombre con letras, números, punto o guion')
    return n

def main(a):
    if not a: return print(__doc__)
    cmd, a = a[0], a[1:]
    if cmd == 'c' and a:
        print(calcular(' '.join(a)))
    elif cmd == 'b' and a:
        hay = [l for l in open(os.path.join(RAIZ, 'MAPA.md')).read().splitlines()
               if re.match(r'[\w-]+/[\w-]+:', l) and a[0].lower() in l.lower()]
        print('\n'.join(hay) or 'Sin coincidencias; mira "## Secciones" en MAPA.md.')
    elif cmd == 'r':
        sys.exit(subprocess.run([sys.executable, os.path.join(RAIZ, 'notas', 'revisar.py'), *a]).returncode)
    elif cmd == 'p' and not a:
        print('\n'.join(plantillas()) or 'Aún no hay plantillas. Guarda una: h.py g nombre archivo')
    elif cmd == 'p' and len(a) >= 2:
        origen = plantillas().get(a[0]) or fin('no existe esa plantilla')
        destino = dentro(a[1])
        if os.path.exists(destino): fin('el destino ya existe; no se sobrescribe')
        texto = open(origen).read()
        for par in a[2:]:
            k, _, val = par.partition('=')
            texto = texto.replace('{{%s}}' % k, val)
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        open(destino, 'x').write(texto)
        faltan = sorted(set(re.findall(r'\{\{(\w+)\}\}', texto)))
        print('Insertada: ' + a[1] + (' · falta llenar: ' + ', '.join(faltan) if faltan else ''))
    elif cmd == 'g' and len(a) == 2:
        origen = dentro(a[1])
        destino = os.path.join(CARPETA, nombre_ok(a[0]))
        if os.path.basename(origen).startswith('.env'): fin('no guardes archivos con secretos')
        if os.path.exists(destino): fin('ya existe una plantilla con ese nombre')
        texto = open(origen).read()
        if re.search(r'(sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}|sb_secret_|-----BEGIN [A-Z ]*PRIVATE KEY)', texto):
            fin('parece traer una clave secreta')
        os.makedirs(CARPETA, exist_ok=True)
        open(destino, 'x').write(texto)
        print('Guardada: ' + a[0])
    else:
        print(__doc__)

if __name__ == '__main__':
    main(sys.argv[1:])
