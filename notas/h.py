#!/usr/bin/env python3
"""Atajos para IAs (gastan pocos tokens).   python3 notas/h.py <letra> ...
c "1200*3+15%"            calcular (15% = 0.15)
b palabra                 buscar sección en MAPA.md
r [archivos]              qué otras secciones revisar
p                         ver plantillas
p nombre destino k=v      insertar plantilla (cambia {{k}} por v; no sobrescribe)
g nombre archivo          guardar un archivo como plantilla
d                         ver temas y formas
d tema salida.svg         crear diseño. Opcional: forma=hoja,flor colores=#f90,#900
                          fondo=#fff uno=gorro n=40 ancho=800 alto=600 semilla=1
t nombre forma=.. colores=..  guardar tema nuevo (fondo= y uno= opcionales)
f nombre forma.svg        guardar forma nueva (lienzo 0 0 100 100, color currentColor)
Repertorio compartido: repo NNA-Game-Studio-AI, carpeta repertorio/."""
import ast, glob, json, os, random, re, subprocess, sys
import xml.etree.ElementTree as ET
from decimal import Decimal, DivisionByZero, InvalidOperation
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def buscar_repertorio():
    """El compartido (NNA-Game-Studio-AI/repertorio) si está clonado; si no, uno local."""
    for d in [RAIZ] + sorted(glob.glob(os.path.join(os.path.dirname(RAIZ), '*'))):
        r = os.path.join(d, 'repertorio')
        if os.path.basename(d).lower() == 'nna-game-studio-ai' and os.path.isdir(r) and not os.path.islink(r):
            return r, True
    return os.path.join(RAIZ, 'notas', '.repertorio'), False

REP, COMPARTIDO = buscar_repertorio()
CARPETA = os.path.join(REP, 'plantillas')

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

def listar(tipo):
    """nombre -> ruta, dentro del repertorio."""
    c = os.path.join(REP, tipo)
    if not os.path.isdir(c): return {}
    return {n: os.path.join(c, n) for n in sorted(os.listdir(c))
            if os.path.isfile(os.path.join(c, n)) and not os.path.islink(os.path.join(c, n))}

def aviso():
    if not COMPARTIDO:
        print('Ojo: repertorio compartido no disponible; agrega el repo NNA-Game-Studio-AI. Se usa uno local.')

def guardar(tipo, nombre, texto):
    destino = os.path.join(REP, tipo, nombre_ok(nombre))
    if os.path.exists(destino): fin('ya existe; usa otro nombre')
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    open(destino, 'x').write(texto)
    print('Guardado en repertorio: %s/%s (súbelo solo si el usuario dice que sí)' % (tipo, nombre))

COLOR = r'#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?'

def opciones(pares):
    o = {}
    for par in pares:
        k, _, v = par.partition('=')
        if k not in ('forma', 'colores', 'fondo', 'uno', 'n', 'ancho', 'alto', 'semilla'): fin('opción desconocida: ' + k)
        if k in ('colores', 'fondo') and not all(re.fullmatch(COLOR, c) for c in v.split(',')): fin('colores como #ff9900')
        if k in ('n', 'ancho', 'alto', 'semilla') and not (v.isdigit() and int(v) <= 5000): fin(k + ' es un número hasta 5000')
        o[k] = v
    return o

def forma_segura(texto):
    """Solo figuras SVG simples: sin scripts, eventos ni enlaces."""
    if '<!' in texto: fin('la forma no puede llevar DOCTYPE ni comentarios')
    try:
        raiz = ET.fromstring('<g>' + re.sub(r'^\s*<svg[^>]*>|</svg>\s*$', '', texto.strip()) + '</g>')
    except ET.ParseError:
        fin('la forma no es SVG válido')
    for e in raiz.iter():
        if e.tag not in ('g', 'path', 'circle', 'ellipse', 'rect', 'polygon', 'polyline', 'line'): fin('elemento no permitido: ' + e.tag)
        for k, v in e.attrib.items():
            if k.startswith('on') or 'href' in k or 'url(' in v or k == 'style': fin('atributo no permitido: ' + k)
    return ''.join(ET.tostring(h, encoding='unicode').strip() for h in raiz)

def disenar(tema, destino, pares):
    temas, formas = listar('temas'), listar('formas')
    if tema + '.json' not in temas: fin('no existe ese tema; mira: h.py d')
    o = json.load(open(temas[tema + '.json']))
    o.update(opciones(pares))
    o = opciones(['%s=%s' % kv for kv in o.items()])
    def figura(n):
        if n + '.svg' not in formas: fin('no existe la forma ' + n)
        return forma_segura(open(formas[n + '.svg']).read())
    nombres = o['forma'].split(',')
    colores = o['colores'].split(',')
    w, h, n = int(o.get('ancho', 800)), int(o.get('alto', 600)), min(int(o.get('n', 40)), 500)
    azar = random.Random(int(o.get('semilla', 1)))
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d">' % (w, h, w, h), '<defs>']
    out += ['<g id="f%d">%s</g>' % (i, figura(x)) for i, x in enumerate(nombres)]
    out.append('</defs>')
    if o.get('fondo'): out.append('<rect width="100%%" height="100%%" fill="%s"/>' % o['fondo'])
    for _ in range(n):
        t = azar.uniform(.18, .6)
        out.append('<use href="#f%d" color="%s" transform="translate(%.0f %.0f) rotate(%.0f %.1f %.1f) scale(%.2f)"/>' % (
            azar.randrange(len(nombres)), azar.choice(colores), azar.uniform(0, w - 100 * t), azar.uniform(0, h - 100 * t),
            azar.uniform(0, 360), 50 * t, 50 * t, t))
    if o.get('uno'):
        out.append('<g color="%s" transform="translate(%d %d) scale(2)">%s</g>' % (colores[0], w // 2 - 100, 20, figura(o['uno'])))
    out.append('</svg>')
    p = dentro(destino)
    if os.path.exists(p): fin('el destino ya existe; no se sobrescribe')
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'x').write('\n'.join(out) + '\n')
    print('Creado: ' + destino)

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
        aviso()
        print('\n'.join(listar('plantillas')) or 'Aún no hay plantillas. Guarda una: h.py g nombre archivo')
    elif cmd == 'p' and len(a) >= 2:
        origen = listar('plantillas').get(a[0]) or fin('no existe esa plantilla')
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
        if os.path.basename(origen).startswith('.env'): fin('no guardes archivos con secretos')
        texto = open(origen).read()
        if re.search(r'(sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}|sb_secret_|-----BEGIN [A-Z ]*PRIVATE KEY)', texto):
            fin('parece traer una clave secreta')
        aviso()
        guardar('plantillas', a[0], texto)
    elif cmd == 'd' and not a:
        aviso()
        print('temas: ' + ', '.join(n[:-5] for n in listar('temas')))
        print('formas: ' + ', '.join(n[:-4] for n in listar('formas')))
    elif cmd == 'd' and len(a) >= 2:
        disenar(a[0], a[1], a[2:])
    elif cmd == 't' and len(a) >= 3:
        o = opciones(a[1:])
        if 'forma' not in o or 'colores' not in o: fin('faltan forma= y colores=')
        for x in o['forma'].split(',') + ([o['uno']] if o.get('uno') else []):
            if x + '.svg' not in listar('formas'): fin('no existe la forma ' + x)
        aviso()
        guardar('temas', nombre_ok(a[0]) + '.json', json.dumps(o) + '\n')
    elif cmd == 'f' and len(a) == 2:
        limpio = forma_segura(open(dentro(a[1])).read())
        aviso()
        guardar('formas', nombre_ok(a[0]) + '.svg', limpio + '\n')
    else:
        print(__doc__)

if __name__ == '__main__':
    main(sys.argv[1:])
