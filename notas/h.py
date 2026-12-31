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
s                         categorías de habilidades
s cat | cat/sub | palabra solo las habilidades de eso
k cat/sub/nombre que=".." donde=repo:ruta sirve=repo/cat/sub,..   registrar habilidad
m salida.svg altura=1.1 musculo=1.3 torso= brazos= piernas= cabezon= tam=
                          color=#c33 piel=#eab cabeza=forma quieto=1
                          personaje: mismo cuerpo y mismo paso, con variantes
x destino plantilla1 plantilla2.. k=v   combinar plantillas en un archivo
z | z cat | z cat/grupo    piezas ya hechas (2d, 3d, web, negocios); z ?palabra busca en todas
e juegos|web|negocios carpeta      exportar un solo taller (más lo común), para entregarlo aparte
g, f, t, k aceptan al final taller=juegos|web|negocios|comun (por defecto comun)
Super taller compartido: repo NNA-Game-Studio-AI, carpeta talleres/."""
import ast, glob, json, os, random, re, shutil, subprocess, sys
import xml.etree.ElementTree as ET
from decimal import Decimal, DivisionByZero, InvalidOperation
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def buscar_repertorio():
    """El compartido (NNA-Game-Studio-AI/talleres) si está clonado; si no, uno local."""
    if os.path.isfile(os.path.join(RAIZ, 'talleres', 'EXPORTADO')):
        return os.path.join(RAIZ, 'talleres'), True
    for d in [RAIZ] + sorted(glob.glob(os.path.join(os.path.dirname(RAIZ), '*'))):
        r = os.path.join(d, 'talleres')
        if os.path.basename(d).lower() == 'nna-game-studio-ai' and os.path.isdir(r) and not os.path.islink(r):
            return r, True
    return os.path.join(RAIZ, 'notas', '.talleres'), False

REP, COMPARTIDO = buscar_repertorio()
TALLERES = ('comun', 'juegos', 'web', 'negocios')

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
    """nombre -> ruta, juntando todos los talleres."""
    out = {}
    for f in sorted(glob.glob(os.path.join(REP, '*', tipo, '*'))):
        if os.path.isfile(f) and not os.path.islink(f): out.setdefault(os.path.basename(f), f)
    return out

def aviso():
    if not COMPARTIDO:
        print('Ojo: repertorio compartido no disponible; agrega el repo NNA-Game-Studio-AI. Se usa uno local.')

def guardar(tipo, nombre, texto, taller='comun'):
    if taller not in TALLERES: fin('taller: juegos, web, negocios o comun')
    if nombre_ok(nombre) in listar(tipo): fin('ya existe; usa otro nombre')
    destino = os.path.join(REP, taller, tipo, nombre)
    if os.path.exists(destino): fin('ya existe; usa otro nombre')
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    open(destino, 'x').write(texto)
    print('Guardado en taller %s: %s/%s (súbelo solo si el usuario dice que sí)' % (taller, tipo, nombre))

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

def personaje(destino, pares):
    o = {'altura': '1', 'musculo': '1', 'color': '#3f51b5', 'piel': '#e0a878', 'cabeza': '', 'quieto': '0',
         'torso': '', 'brazos': '', 'piernas': '', 'cabezon': '1', 'tam': '1'}
    for par in pares:
        k, _, v = par.partition('=')
        if k not in o: fin('opción desconocida: ' + k)
        o[k] = v
    # cada parte hereda musculo si no se indica
    for k in ('torso', 'brazos', 'piernas'):
        o[k] = o[k] or o['musculo']
    for k in ('altura', 'musculo', 'torso', 'brazos', 'piernas', 'cabezon', 'tam'):
        if not re.fullmatch(r'\d+(\.\d+)?', o[k]) or not .5 <= float(o[k]) <= 2: fin(k + ' entre 0.5 y 2')
    if not all(re.fullmatch(COLOR, o[k]) for k in ('color', 'piel')): fin('colores como #ff9900')
    alto, c, piel = float(o['altura']), o['color'], o['piel']
    def miembro(x, y, largo, grosor, color, fase):
        anim = '' if o['quieto'] == '1' else ('<animateTransform attributeName="transform" type="rotate" values="%d %d %d;%d %d %d;%d %d %d" dur="0.9s" repeatCount="indefinite"/>'
               % (fase, x, y, -fase, x, y, fase, x, y))
        return '<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="%.1f" stroke-linecap="round">%s</line>' % (x, y, x, y + largo, color, grosor, anim)
    if o['cabeza']:
        f = listar('formas').get(o['cabeza'] + '.svg') or fin('no existe la forma ' + o['cabeza'])
        cabeza = '<g color="%s" transform="translate(76 22) scale(0.48)">%s</g>' % (piel, forma_segura(open(f).read()))
    else:
        cabeza = '<circle cx="100" cy="48" r="22" fill="%s"/>' % piel
    # la cabeza no se deforma al cambiar la altura
    cabeza = '<g transform="translate(100 48) scale(1 %.3f) translate(-100 -48)">%s</g>' % (1 / alto, cabeza)
    cabeza = '<g transform="translate(100 70) scale(%s) translate(-100 -70)">%s</g>' % (o['cabezon'], cabeza)
    ancho = 17 * float(o['torso'])
    partes = [miembro(100, 150, 70, 14 * float(o['piernas']), '#37474f', -25), miembro(100, 82, 56, 10 * float(o['brazos']), piel, 30),
              '<rect x="%.1f" y="72" width="%.1f" height="84" rx="14" fill="%s"/>' % (100 - ancho, 2 * ancho, c),
              miembro(100, 150, 70, 14 * float(o['piernas']), '#455a64', 25), miembro(100, 82, 56, 10 * float(o['brazos']), piel, -30), cabeza]
    # la altura escala desde los pies (y=227), así el paso es el mismo
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -200 200 440" width="%d" height="%d">\n'
           '<g transform="translate(100 227) scale(1 %.2f) translate(-100 -227)">\n%s\n</g>\n</svg>\n') % (200 * float(o['tam']), 440 * float(o['tam']), alto, '\n'.join(partes))
    escribir(destino, svg)

def escribir(destino, texto):
    p = dentro(destino)
    if os.path.exists(p): fin('el destino ya existe; no se sobrescribe')
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'x').write(texto)
    print('Creado: ' + destino)

def combinar(destino, resto):
    nombres = [x for x in resto if '=' not in x]
    if not nombres: fin('indica al menos una plantilla')
    hay = listar('plantillas')
    texto = '\n'.join(open(hay.get(n) or fin('no existe la plantilla ' + n)).read().rstrip('\n') for n in nombres) + '\n'
    for par in resto:
        if '=' in par:
            k, _, v = par.partition('=')
            texto = texto.replace('{{%s}}' % k, v)
    escribir(destino, texto)

def main(a):
    if not a: return print(__doc__)
    cmd, a = a[0], a[1:]
    taller = 'comun'
    if cmd in ('g', 'f', 't', 'k') and a and a[-1].startswith('taller='):
        taller, a = a[-1][7:], a[:-1]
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
        guardar('plantillas', a[0], texto, taller)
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
        guardar('temas', nombre_ok(a[0]) + '.json', json.dumps(o) + '\n', taller)
    elif cmd == 'f' and len(a) == 2:
        limpio = forma_segura(open(dentro(a[1])).read())
        aviso()
        guardar('formas', nombre_ok(a[0]) + '.svg', limpio + '\n', taller)
    elif cmd == 'm' and a:
        personaje(a[0], a[1:])
    elif cmd == 'x' and len(a) >= 2:
        combinar(a[0], a[1:])
    elif cmd == 's':
        aviso()
        todas = {f.split(os.sep + 'habilidades' + os.sep)[1][:-5].replace(os.sep, '/'): f
                 for f in sorted(glob.glob(os.path.join(REP, '*', 'habilidades', '*', '*', '*.json'))) if not os.path.islink(f)}
        if not a:
            cats = {}
            for n in todas:
                c, sub, _ = n.split('/')
                cats.setdefault(c, set()).add(sub)
            print('\n'.join('%s: %s' % (c, ', '.join(sorted(v))) for c, v in cats.items()) or 'Aún no hay habilidades.')
            return
        busca = a[0].lower().strip('/')
        # primero por categoría; si no es una categoría, por palabra o proyecto
        hay = {n: f for n, f in todas.items() if (n + '/').startswith(busca + '/')}
        for n, f in (hay or todas).items():
            o = json.load(open(f))
            if hay or busca in ' '.join([n, o['que'], *o['sirve']]).lower():
                hay[n] = f
                print('%s: %s | código: %s | sirve en: %s' % (n, o['que'], o['donde'], ', '.join(o['sirve'])))
        if not hay: print('Ninguna habilidad registrada para eso; créala solo si hace falta y regístrala con k.')
    elif cmd == 'k' and len(a) == 4:
        partes = a[0].split('/')
        if len(partes) != 3: fin('nombre como categoria/subseccion/nombre')
        o = dict(x.partition('=')[::2] for x in a[1:])
        if set(o) != {'que', 'donde', 'sirve'} or not all(o.values()): fin('faltan que=, donde= o sirve=')
        o['sirve'] = o['sirve'].split(',')
        aviso()
        cat = os.path.join('habilidades', nombre_ok(partes[0]), nombre_ok(partes[1]))
        if taller not in TALLERES: fin('taller: juegos, web, negocios o comun')
        destino = os.path.join(REP, taller, cat, nombre_ok(partes[2]) + '.json')
        if os.path.exists(destino): fin('ya existe; usa otro nombre')
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        open(destino, 'x').write(json.dumps(o, ensure_ascii=False) + '\n')
        print('Guardado en taller %s: %s (súbelo solo si el usuario dice que sí)' % (taller, a[0]))
    elif cmd == 'z':
        aviso()
        grupos = {}
        for f in sorted(glob.glob(os.path.join(REP, '*', 'piezas', '*', '*.txt'))):
            if not os.path.islink(f):
                grupos['/'.join(f.split(os.sep)[-2:])[:-4]] = f
        def lineas(f): return open(f).read().splitlines()
        q = a[0].lower() if a else ''
        if not q:
            cats = {}
            for n, f in grupos.items(): cats.setdefault(n.split('/')[0], []).append(len(lineas(f)) - 1)
            print('\n'.join('%s: %d grupos, %d piezas' % (c, len(v), sum(v)) for c, v in cats.items()) or 'No hay catálogo de piezas.')
        elif q.startswith('?') and len(q) > 1:
            hay = ['%s | %s' % (n, l) for n, f in grupos.items() for l in lineas(f)[1:] if q[1:] in l.lower()]
            print('\n'.join(hay[:40]) or 'Sin coincidencias.')
            if len(hay) > 40: print('... y %d más; usa una palabra más precisa' % (len(hay) - 40))
        elif q in grupos: print('\n'.join(lineas(grupos[q])))
        else:
            sub = ['%s: %d' % (n, len(lineas(f)) - 1) for n, f in grupos.items() if n.startswith(q + '/')]
            print('\n'.join(sub) or fin('no existe; mira: h.py z'))
    elif cmd == 'e' and len(a) == 2:
        if a[0] not in TALLERES[1:]: fin('e juegos|web|negocios carpeta')
        salida = os.path.realpath(a[1])
        if os.path.exists(salida): fin('la carpeta ya existe')
        for t in ('comun', a[0]):
            shutil.copytree(os.path.join(REP, t), os.path.join(salida, 'talleres', t), ignore=lambda d, n: [x for x in n if os.path.islink(os.path.join(d, x))])
        os.makedirs(os.path.join(salida, 'notas'))
        shutil.copy(os.path.abspath(__file__), os.path.join(salida, 'notas', 'h.py'))
        open(os.path.join(salida, 'talleres', 'EXPORTADO'), 'w').write(a[0] + '\n')
        print('Exportado el taller de %s en %s. Revisa derechos de cada elemento antes de venderlo.' % (a[0], a[1]))
    else:
        print(__doc__)

if __name__ == '__main__':
    main(sys.argv[1:])
