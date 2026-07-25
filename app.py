from flask import Flask,current_app, render_template, request, redirect, url_for, Response, send_file, json, jsonify, g, session
from flask_mysqldb import MySQL
from flask_login import LoginManager, login_required, logout_user, login_user, current_user, UserMixin
from config import config
from io import BytesIO
from datetime import datetime
import datetime as dt
import base64
import io
import os
import mimetypes
from datetime import date
import smtplib, ssl
from flask_cors import CORS
from werkzeug.utils import secure_filename
from werkzeug.security import check_password_hash, generate_password_hash
import pandas as pd
from openpyxl import Workbook
from openpyxl.utils.dataframe import dataframe_to_rows

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Spacer, Image as RLImage, Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.fonts import addMapping
from reportlab.lib.enums import TA_LEFT, TA_CENTER
import fitz

from PIL import Image

app = Flask(__name__,static_folder="static")
app.config.from_object(config[os.environ.get('FLASK_CONFIG', 'development')])
app.config['MAX_CONTENT_LENGTH'] = 20 * 1024 * 1024
allowed_origins = [origin.strip() for origin in os.environ.get("CORS_ORIGINS", "").split(",") if origin.strip()]
if allowed_origins:
    CORS(
        app,
        resources={r"/*": {"origins": allowed_origins}},
        supports_credentials=True,
        allow_headers=["Content-Type", "Authorization", "X-Requested-With"],
        methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"]
    )
db = MySQL(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

VALID_EMPRESA_CATEGORIAS = (
    'ALOJAMIENTOS',
    'VENTA DE INMUEBLES',
    'RENTA DE APARTAMENTOS',
    'TS NETWORK',
    'PUBLICIDAD',
    'VENTA DE ARTÍCULOS',
    'CONTACTOS PARA VACANTES',
    'FINANZAS',
)
VALID_EMPRESA_CATEGORIAS_SET = set(VALID_EMPRESA_CATEGORIAS)


def _load_manifest():
    manifest_path = os.path.join(current_app.static_folder, "dist", "manifest.json")
    with open(manifest_path, encoding="utf-8") as f:
        return json.load(f)
    
@app.context_processor
def inject_helpers():
    return {"vite_asset": vite_asset}

def _pick_entry(man):
    # 1) Preferimos main.jsx|tsx (si existiera)
    for k in ("src/main.jsx", "src/main.tsx"):
        if k in man:
            return man[k]

    # 2) Fallback común cuando Vite usa el HTML como entrada
    if "index.html" in man:
        return man["index.html"]

    # 3) Último recurso: primer objeto con isEntry=true
    for item in man.values():
        if isinstance(item, dict) and item.get("isEntry"):
            return item

    raise RuntimeError("No se encontró ninguna entrada con isEntry en manifest.json")

def vite_asset(kind: str):
    """
    kind: 'js' o 'css'
    """
    man = _load_manifest()
    entry = _pick_entry(man)

    if kind == "js":
        return url_for("static", filename=f"dist/{entry['file']}")
    if kind == "css":
        css = entry.get("css", [])
        return url_for("static", filename=f"dist/{css[0]}") if css else ""
    raise ValueError("kind inválido (usa 'js' o 'css')")


def _looks_like_password_hash(password):
    return isinstance(password, str) and (
        password.startswith('scrypt:')
        or password.startswith('pbkdf2:')
        or password.startswith('sha256$')
    )


def _password_matches(stored_password, candidate_password):
    if _looks_like_password_hash(stored_password):
        return check_password_hash(stored_password, candidate_password)
    return stored_password == candidate_password


def _hash_password(password):
    return password


def _digits_only(value):
    return ''.join(ch for ch in str(value or '') if ch.isdigit())


def registrar_movimiento(cursor, mov, nombre=None, telefono=None, datonuevo=None, agente=None):
    cursor.execute(
        "INSERT INTO movimientos (mov, date_mov, agente, nombre, telefono, datonuevo) VALUES (%s, NOW(), %s, %s, %s, %s)",
        (mov, agente or current_user.fullname, nombre, telefono, datonuevo)
    )

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.before_request
def load_user_data():
    if current_user.is_authenticated:
        cursor = db.connection.cursor()
        cursor.execute("SELECT idtarea, titulo, descripcion, hora_rec, preaviso FROM recordatorios WHERE agente = %s AND realizada = 0 AND fecha_rec = current_date;", (current_user.fullname,))
        g.recordatorios = cursor.fetchall()
        cursor.close()
    else:
        g.recordatorios = []



@app.route('/logout')
def logout():
    cursor = db.connection.cursor()
    cursor.execute("insert into movimientos (mov, date_mov, agente) VALUES ('Cerró sesión.', now(), %s)", (current_user.fullname,))
    db.connection.commit()
    cursor.close()
    logout_user()
    return redirect(url_for('login'))

@app.route('/get_motivos', methods=['GET'])
@login_required
def get_motivos():
    cursor = db.connection.cursor()
    cursor.execute("SELECT * FROM motivos ORDER BY razon ASC;")
    motivos = cursor.fetchall()
    result = [{'razon': motivo[0]} for motivo in motivos]
    return jsonify(result)

@app.route('/seguimiento/<telefono>/<nombre>')
@login_required
def seguimiento(telefono, nombre):
    cursor = db.connection.cursor()
    cursor.execute('select empresa, nombre, telefono, email, motivo, cotizacion, cotizaciontotal, fecha, tareas.tarea, fecha_tarea, DATE_FORMAT(STR_TO_DATE(hora_tarea, "%%h:%%i"), "%%h:%%i %%p"), registros.tarea, nota_rechazo, agente, direccion, tareas.color, DATE_FORMAT(fecha_tarea, "%%d %%M %%Y") from registros join tareas on tareas.idtarea = registros.tarea where telefono = %s and estado = "registro" and nombre = %s order by fecha desc;', (telefono, nombre))
    registros = cursor.fetchall()
    if not registros:
        cursor.close()
        return render_template('error404.html'), 404
    cursor.execute('SELECT mov, DATE_FORMAT(date_mov, "%%d %%M %%Y • %%h:%%i %%p"), agente, nombre, telefono, datonuevo FROM movimientos WHERE nombre = %s or telefono = %s ORDER BY date_mov DESC;', (nombre, telefono))
    movimientos = cursor.fetchall()
    #cursor.execute(f"SELECT pregunta, respuesta, fecha from registros where telefono = '{telefono}' and estado = 'pregunta';")
    #preguntas = cursor.fetchall()
    preguntas = None
    cursor.execute("SELECT idtarea, tarea from tareas")
    tareas = cursor.fetchall()
    cursor.execute("SELECT empresa from clientes;")
    empresas = cursor.fetchall()
    cursor.execute("SELECT fullname from auth;")
    agentes = cursor.fetchall()
    cursor.execute("SELECT id, nombre, DATE_FORMAT(fechasubido, '%%d/%%m/%%Y a las %%h:%%i %%p'), agente FROM documentos WHERE idfecha = %s ORDER BY fechasubido DESC;", (registros[0][7],))
    documentos = cursor.fetchall()
    return render_template('seguimiento.html', registros=registros, movimientos=movimientos, preguntas=preguntas, tareas=tareas, empresas=empresas, agentes=agentes, documentos=documentos)

@app.route('/upload', methods=['POST'])
@login_required
def upload_file():
    if 'file' not in request.files:
        return redirect(request.url)

    files = request.files.getlist('file')
    if not files or all(file.filename == '' for file in files):
        return redirect(request.url)

    telefono = request.form.get('telefono')
    nombre = request.form.get('nombre')
    idfecha = request.form.get('idfecha')
    nombres_personalizados = request.form.get('file_names') or '[]'
    try:
        nombres_personalizados = json.loads(nombres_personalizados)
    except Exception:
        nombres_personalizados = []

    if not telefono or not nombre:
        return redirect(request.url)

    cursor = db.connection.cursor()
    for index, file in enumerate(files):
        if file and file.filename != '':
            original_name = secure_filename(file.filename)
            custom_name = ''
            if index < len(nombres_personalizados):
                custom_name = secure_filename((nombres_personalizados[index] or '').strip())
            if custom_name:
                original_ext = os.path.splitext(original_name)[1]
                custom_ext = os.path.splitext(custom_name)[1]
                filename = custom_name if custom_ext else f"{custom_name}{original_ext}"
            else:
                filename = original_name
            file_data = file.read()
            cursor.execute("INSERT INTO documentos (idfecha, documento, nombre, fechasubido, agente) VALUES (%s, %s, %s, NOW(), %s)", (idfecha, file_data, filename, current_user.fullname))
            registrar_movimiento(cursor, 'Subió un archivo al seguimiento.', nombre=nombre, telefono=telefono, datonuevo=filename)

    db.connection.commit()
    cursor.close()
    return redirect(url_for('seguimiento', telefono=telefono, nombre=nombre))

@app.route('/document/<int:document_id>')
@login_required
def get_document(document_id):
    cursor = db.connection.cursor()
    cursor.execute(
        """
        SELECT documentos.nombre, documentos.documento, registros.nombre, registros.telefono
        FROM documentos
        LEFT JOIN registros ON registros.fecha = documentos.idfecha AND registros.estado = 'registro'
        WHERE documentos.id = %s
        LIMIT 1
        """,
        (document_id,)
    )
    document = cursor.fetchone()

    if document:
        filename, file_data, nombre_cliente, telefono_cliente = document
        download = request.args.get('download') == '1'
        movimiento = 'Descargó un archivo del seguimiento.' if download else 'Visualizó un archivo del seguimiento.'
        registrar_movimiento(cursor, movimiento, nombre=nombre_cliente, telefono=telefono_cliente, datonuevo=filename)
        db.connection.commit()
        cursor.close()
        mimetype = mimetypes.guess_type(filename)[0] or 'application/octet-stream'
        return send_file(BytesIO(file_data), mimetype=mimetype, download_name=filename, as_attachment=download)
    cursor.close()
    return "Documento no encontrado", 404

@app.route('/document/<int:document_id>/delete', methods=['POST'])
@login_required
def delete_document(document_id):
    telefono = request.form.get('telefono')
    nombre = request.form.get('nombre')
    cursor = db.connection.cursor()
    cursor.execute("SELECT nombre FROM documentos WHERE id = %s", (document_id,))
    document = cursor.fetchone()
    if not document:
        cursor.close()
        return redirect(url_for('seguimiento', telefono=telefono, nombre=nombre))
    filename = document[0]
    cursor.execute("DELETE FROM documentos WHERE id = %s", (document_id,))
    registrar_movimiento(cursor, 'Eliminó un archivo del seguimiento.', nombre=nombre, telefono=telefono, datonuevo=filename)
    db.connection.commit()
    cursor.close()
    return redirect(url_for('seguimiento', telefono=telefono, nombre=nombre))

@app.route('/usuarios/nuevousuario', methods=['GET', 'POST'])
@login_required
def altaUsuario():
    if request.method == 'POST':
        usuario = request.form['usuario'].lower().strip().replace(' ','')
        password = _hash_password(request.form['contrasena'])
        fullname = request.form['nombre'].upper()
        rol = request.form['rol']
        cursor = db.connection.cursor()
        cursor.execute("INSERT INTO auth VALUES (%s, %s, %s, %s)", (usuario, password, fullname, rol))
        cursor.execute("insert into movimientos (mov, date_mov, agente, datonuevo) values ('Agregó un usuario nuevo.', now(), %s, %s);", (current_user.fullname, fullname))
        db.connection.commit()
        cursor.close()
        return redirect(url_for('dashboard'))
    return render_template('altauser.html')

@app.route('/usuarios/editarusuario', methods=['GET', 'POST'])
@login_required
def editarUsuario():
    if request.method == 'POST':
        usuario = request.form['usuario']
        password = request.form.get('contrasena', '').strip()
        fullname = request.form['nombre'].upper()
        rol = request.form['rol']
        cursor = db.connection.cursor()
        cursor.execute("select fullname, password from auth where user = %s", (usuario,))
        usuario_actual = cursor.fetchone()
        if not usuario_actual:
            cursor.close()
            return redirect(url_for('usuarios'))
        password_guardada = _hash_password(password) if password else usuario_actual[1]
        cursor.execute("update registros set agente = %s where agente = %s", (fullname, usuario_actual[0]))
        cursor.execute("update pagos set agente = %s where agente = %s", (fullname, usuario_actual[0]))
        cursor.execute("update movimientos set agente = %s where agente = %s", (fullname, usuario_actual[0]))
        cursor.execute("UPDATE auth SET password = %s, fullname = %s, rol = %s WHERE user = %s", (password_guardada, fullname, rol, usuario))
        cursor.execute("insert into movimientos (mov, date_mov, agente, datonuevo) values ('Modificó un usuario.', now(), %s, %s)", (current_user.fullname, usuario.upper()))
        db.connection.commit()
        cursor.close()
    return redirect(url_for('dashboard'))

@app.route('/usuarios/gestionusuario', methods=['GET', 'POST'])
@login_required
def gestionUsuario():
    if request.method == 'POST':
        usuario = request.form['eliminar']
        cursor = db.connection.cursor()
        cursor.execute("SELECT * FROM auth where user=%s", (usuario,))
        tablas =  cursor.fetchall()
        return render_template('moduser.html', tablas=tablas)
    return redirect(url_for('usuarios'))

@app.route('/usuarios/getBreaks', methods=['GET', 'POST'])
@login_required
def getBreaks():
    usuario = request.form.get('eliminar') or request.values.get('usuario')
    if not usuario:
        return redirect(url_for('breaks'))

    scope = request.values.get('scope', 'last5')

    ref_str = request.values.get('date')
    try:
        ref_date = date.fromisoformat(ref_str) if ref_str else date.today()
    except Exception:
        ref_date = date.today()

    cursor = db.connection.cursor()

    base_sql = """
        SELECT minutos, segundos, id_usuario, created_at
        FROM timer
        WHERE id_usuario = %s
    """

    # 4) Query de filas según el scope
    if scope == 'day':
        sql_rows = base_sql + " AND DATE(created_at) = %s ORDER BY created_at DESC"
        params_rows = (usuario, ref_date)
    elif scope == 'week':
        # Semana ISO (3 => ISO, empieza lunes)
        sql_rows = base_sql + " AND YEARWEEK(created_at, 3) = YEARWEEK(%s, 3) ORDER BY created_at DESC"
        params_rows = (usuario, ref_date)
    elif scope == 'month':
        sql_rows = (base_sql +
                    " AND YEAR(created_at) = YEAR(%s) AND MONTH(created_at) = MONTH(%s) "
                    " ORDER BY created_at DESC")
        params_rows = (usuario, ref_date, ref_date)
    else:
        # last5 por defecto
        sql_rows = base_sql + " ORDER BY created_at DESC LIMIT 5"
        params_rows = (usuario,)

    # 5) Recuperar filas para mostrar
    cursor.execute(sql_rows, params_rows)
    tablas = cursor.fetchall()

    # 6) Totales del mismo conjunto mostrado (incluye LIMIT si aplica)
    #    Casteo robusto por si minutos/segundos son VARCHAR o tienen NULL
    sql_total = f"""
        SELECT
            COALESCE(SUM(
                COALESCE(CAST(t.minutos AS UNSIGNED), 0) * 60
              + COALESCE(CAST(t.segundos AS UNSIGNED), 0)
            ), 0) AS total_seconds,
            COUNT(*) AS n_registros
        FROM (
            {sql_rows}
        ) AS t
    """
    cursor.execute(sql_total, params_rows)
    total_seconds, n_registros = cursor.fetchone()

    # 7) Formato HH:MM:SS en Python
    hh = total_seconds // 3600
    mm = (total_seconds % 3600) // 60
    ss = total_seconds % 60
    total_str = f"{int(hh):02d}:{int(mm):02d}:{int(ss):02d}"

    return render_template(
        'viewbreacks.html',
        tablas=tablas,
        usuario=usuario,
        scope=scope,
        ref_date=ref_date.isoformat(),
        total_str=total_str,
        n_registros=n_registros
    )

@app.route('/download_excel', methods=['GET'])
@login_required
def download_excel():
    mes = request.args.get('mes')  
    
    if not mes:
        return "Mes no proporcionado", 400

    
    cursor = db.connection.cursor()

    
    start_date = f"{mes}-01"  
    end_date = f"{mes}-01"   
    
    query = """
    SELECT id_usuario, minutos, segundos, created_at AS fecha
    FROM timer
    WHERE created_at BETWEEN %s AND LAST_DAY(%s)
    ORDER BY created_at
    """
    
    cursor.execute(query, (start_date, end_date))  
    data = cursor.fetchall()  
    
    wb = Workbook()

    for usuario_id in set(row[0] for row in data):  
        usuario_data = [row for row in data if row[0] == usuario_id]  
        df = pd.DataFrame(usuario_data, columns=["Usuario ID", "Minutos", "Segundos", "Fecha"])

        sheet = wb.create_sheet(title=f"Usuario_{usuario_id}")
        
        for r in dataframe_to_rows(df, index=False, header=True):
            sheet.append(r)

    
    del wb['Sheet']

    excel_file = BytesIO()
    wb.save(excel_file)
    excel_file.seek(0)

    cursor.close()

    return send_file(excel_file, as_attachment=True, download_name=f"horas_{mes}.xlsx", mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

@app.route('/usuarios/eliminarusuario', methods=['GET', 'POST'])
@login_required
def eliminarUsuario():
    if request.method == 'POST':
        eliminar = request.form['eliminar']
        cursor = db.connection.cursor()
        cursor.execute("DELETE FROM auth where user = %s", (eliminar,))
        cursor.execute("INSERT INTO movimientos (mov, date_mov, agente, datonuevo) VALUES ('Eliminó un usuario.', now(), %s, %s);", (current_user.fullname, eliminar.upper()))
        db.connection.commit()
        cursor.close()
    return redirect(url_for('usuarios'))

@app.route('/empresas/logo/<empresa>', methods=['GET'])
@login_required
def get_image(empresa):
    cursor = db.connection.cursor()
    cursor.execute("SELECT logo FROM clientes WHERE empresa = %s;", (empresa,))
    row = cursor.fetchone()
    cursor.close()

    if row and row[0]:
        image_data = row[0]
        return send_file(io.BytesIO(image_data), mimetype='image/png')
    else:
        return 'No image found', 404

@app.route('/empresas/imagenes/<empresa>/<articulo>/<precio>', methods=['GET'])
@login_required
def get_image_art(empresa, articulo, precio):
    cursor = db.connection.cursor()
    cursor.execute("SELECT imagen FROM clientes_articulos WHERE empresa = %s and precio = %s and articulo = %s;", (empresa, precio, articulo))
    row = cursor.fetchone()
    cursor.close()
    if not row or not row[0]:
        return 'No image found', 404
    imagen = row[0]
    if imagen:
        return send_file(io.BytesIO(imagen), mimetype='image/png')
    else:
        return 'No Image', 404

@app.route('/empresas/<empresa>', methods=['GET', 'POST'])
@login_required
def moduloEmpresa(empresa):
    cursor = db.connection.cursor()
    cursor.execute("SELECT * FROM clientes WHERE empresa = %s;", (empresa,))
    new = cursor.fetchone()
    cursor.execute("""
        SELECT articulo, precio, descripcion, imagen, vendido
        FROM clientes_articulos
        WHERE empresa = %s
        ORDER BY
            CASE WHEN COALESCE(orden, 0) > 0 THEN 0 ELSE 1 END,
            orden ASC,
            LENGTH(descripcion) ASC,
            articulo ASC;
    """, (empresa,))
    articulos = cursor.fetchall()
    cursor.execute("SELECT idtarea, tarea FROM tareas;")
    tareas = cursor.fetchall()
    cursor.execute("SELECT nombre, telefono FROM registros WHERE telefono != '' and nombre != '' and estado = 'registro' GROUP BY telefono;")
    repetidos = cursor.fetchall()
    cursor.close()
    return render_template('empresa.html', new=new, articulos=articulos, tareas=tareas, repetidos=repetidos, categorias_empresas=VALID_EMPRESA_CATEGORIAS)

@app.route('/empresas/nueva', methods=['GET', 'POST'])
@login_required
def nuevaEmpresa():
    nuevo = request.form.get('nuevo').strip().upper()
    cursor = db.connection.cursor()
    cursor.execute("INSERT INTO clientes (fecha_creacion, empresa, visible) VALUES (current_date(), %s, 1);", (nuevo,))
    cursor.execute("INSERT INTO movimientos (mov, date_mov, agente, datonuevo) VALUES ('Agregó una nueva empresa.',  now(), %s, %s)", (current_user.fullname, nuevo))
    db.connection.commit()
    cursor.close()
    return jsonify({'status': 'success', 'redireccion': nuevo})

@app.route('/empresas/modificar', methods=['GET', 'POST'])
@login_required
def modificarEmpresa():
    accion = request.form.get('accion')
    empresa = request.form.get('empresa')
    cursor = db.connection.cursor()
    if accion == 'editar':
        datonuevo = request.form.get('datonuevo').upper().strip()
        if datonuevo:
            cursor.execute("UPDATE clientes SET empresa = %s WHERE empresa = %s;", (datonuevo, empresa))
            cursor.execute("UPDATE clientes_articulos SET empresa = %s WHERE empresa = %s;", (datonuevo, empresa))
            cursor.execute("UPDATE hojas SET empresa = %s WHERE empresa = %s;", (datonuevo, empresa))
            cursor.execute("UPDATE pagos SET empresa = %s WHERE empresa = %s;", (datonuevo, empresa))
            cursor.execute("UPDATE registros SET empresa = %s WHERE empresa = %s;", (datonuevo, empresa))
            cursor.execute("INSERT INTO movimientos (mov, date_mov, agente, datonuevo) VALUES (%s,  now(), %s, %s)", (f"Modificó la empresa {empresa}.", current_user.fullname, datonuevo))
    elif accion == 'visible':
        datonuevo = request.form.get('datonuevo')
        cursor.execute("UPDATE clientes SET visible = %s WHERE empresa = %s;", (datonuevo, empresa))
        cursor.execute("INSERT INTO movimientos (mov, date_mov, agente, datonuevo) VALUES ('Cambió la visibilidad de una empresa.',  now(), %s, %s)", (current_user.fullname, empresa))
    else:
        cursor.execute("DELETE FROM clientes WHERE empresa = %s;", (empresa,))
        cursor.execute("DELETE FROM clientes_articulos WHERE empresa = %s;", (empresa,))
        cursor.execute("INSERT INTO movimientos (mov, date_mov, agente, datonuevo) VALUES ('Eliminó una empresa.',  now(), %s, %s)", (current_user.fullname, empresa))
    db.connection.commit()
    cursor.close()
    return jsonify({'status': 'success'})

@app.route('/empresas/articulos/vendido', methods=['POST'])
@login_required
def empresArticuloVendido():
    empresa = request.form.get('empresa')
    articulo = request.form.get('articulo')
    vendido = request.form.get('vendido')
    cursor = db.connection.cursor()
    cursor.execute("UPDATE clientes_articulos SET vendido = %s WHERE empresa = %s and articulo = %s;", (vendido, empresa, articulo))
    if vendido == '1':
        cursor.execute("INSERT INTO movimientos (mov, date_mov, agente, datonuevo) VALUES (%s,  now(), %s, %s)", (f"Marcó como VENDIDO a un artículo de la empresa {empresa}.", current_user.fullname, articulo))
    else:
        cursor.execute("INSERT INTO movimientos (mov, date_mov, agente, datonuevo) VALUES (%s,  now(), %s, %s)", (f"Desmarcó como VENDIDO a un artículo de la empresa {empresa}.", current_user.fullname, articulo))
    db.connection.commit()
    cursor.close()
    return jsonify({'status': 'success'})

@app.route('/empresas/articulos/orden', methods=['POST'])
@login_required
def actualizarOrdenArticulos():
    empresa = (request.form.get('empresa') or '').strip()
    try:
        articulos_orden = json.loads(request.form.get('orden') or '[]')
    except Exception:
        return jsonify({'status': 'error', 'message': 'El orden recibido no es válido.'}), 400

    if not empresa or not isinstance(articulos_orden, list):
        return jsonify({'status': 'error', 'message': 'Datos de orden incompletos.'}), 400

    cursor = db.connection.cursor()
    for posicion, articulo_data in enumerate(articulos_orden, start=1):
        articulo = (articulo_data.get('articulo') or '').strip().upper()
        precio = str(articulo_data.get('precio') or '').strip()
        if not articulo or not precio:
            continue
        cursor.execute(
            "UPDATE clientes_articulos SET orden = %s WHERE empresa = %s AND articulo = %s AND precio = %s;",
            (posicion, empresa, articulo, precio)
        )

    cursor.execute(
        "INSERT INTO movimientos (mov, date_mov, agente, datonuevo) VALUES (%s, now(), %s, %s)",
        (f"Modificó el orden de artículos de la empresa {empresa}.", current_user.fullname, empresa)
    )
    db.connection.commit()
    cursor.close()
    return jsonify({'status': 'success'})

@app.route('/empresas/articulos/orden/reset', methods=['POST'])
@login_required
def resetearOrdenArticulos():
    empresa = (request.form.get('empresa') or '').strip()
    if not empresa:
        return jsonify({'status': 'error', 'message': 'Empresa no indicada.'}), 400

    cursor = db.connection.cursor()
    cursor.execute("UPDATE clientes_articulos SET orden = 0 WHERE empresa = %s;", (empresa,))
    cursor.execute(
        "INSERT INTO movimientos (mov, date_mov, agente, datonuevo) VALUES (%s, now(), %s, %s)",
        (f"Restableció el orden de artículos de la empresa {empresa}.", current_user.fullname, empresa)
    )
    db.connection.commit()
    cursor.close()
    return jsonify({'status': 'success'})

@app.route('/empresas/actualizar', methods=['POST'])
@login_required
def actualizar_empresa():
    empresa = request.form.get('empresa')
    datos = request.form.get('datos')
    que_vende = request.form.get('que_vende')
    clasificacion = (request.form.get('clasificacion') or '').strip().upper()
    if clasificacion not in VALID_EMPRESA_CATEGORIAS_SET:
        return jsonify({
            'status': 'error',
            'message': 'Seleccioná una clasificación válida antes de guardar la empresa.'
        }), 400
    introduccion = request.form.get('introduccion')
    tener_en_cuenta = request.form.get('tener_en_cuenta')
    estructura = request.form.get('estructura')
    c_no_interesado = request.form.get('c_no_interesado')
    c_potencial = request.form.get('c_potencial')
    c_interesado = request.form.get('c_interesado')
    speech_entrada = request.form.get('speech_entrada')
    speech_salida = request.form.get('speech_salida')
    reglas = request.form.get('reglas')
    formas_pago = request.form.get('formas_pago')
    preguntas_frecuentes = request.form.get('preguntas_frecuentes')
    terminologias = request.form.get('terminologias')
    archivo = request.files.get('logo')
    
    cursor = db.connection.cursor()
    if archivo:
        logo_data = archivo.read()
        cursor.execute("UPDATE clientes SET datos=%s, que_vende=%s, clasificacion=%s, introduccion=%s, tener_en_cuenta=%s, estructura=%s, c_no_interesado=%s, c_potencial=%s, c_interesado=%s, speech_entrada=%s, speech_salida=%s, reglas=%s, formas_pago=%s, preguntas_frecuentes=%s, terminologias=%s, logo=%s WHERE empresa=%s", (datos, que_vende, clasificacion, introduccion, tener_en_cuenta, estructura, c_no_interesado, c_potencial, c_interesado, speech_entrada, speech_salida, reglas, formas_pago, preguntas_frecuentes, terminologias, logo_data, empresa))
    else:
        cursor.execute("UPDATE clientes SET datos=%s, que_vende=%s, clasificacion=%s, introduccion=%s, tener_en_cuenta=%s, estructura=%s, c_no_interesado=%s, c_potencial=%s, c_interesado=%s, speech_entrada=%s, speech_salida=%s, reglas=%s, formas_pago=%s, preguntas_frecuentes=%s, terminologias=%s WHERE empresa=%s", (datos, que_vende, clasificacion, introduccion, tener_en_cuenta, estructura, c_no_interesado, c_potencial, c_interesado, speech_entrada, speech_salida, reglas, formas_pago, preguntas_frecuentes, terminologias, empresa))
        
    articulos = json.loads(request.form.get('articulos'))
    cursor.execute("SELECT COALESCE(MAX(orden), 0) FROM clientes_articulos WHERE empresa = %s;", (empresa,))
    orden_base = cursor.fetchone()[0] or 0
    siguiente_orden = orden_base + 1 if orden_base > 0 else 0
    if articulos:
        for index, art in enumerate(articulos):
            archivo_key = f'archivo_{index}'
            articulo_nombre = art[0].strip().upper()
            precio = art[1].strip()
            descripcion = art[2]
            imagen_existente = art[3].strip()
            partes = imagen_existente.split('æ')
            if partes[0].strip() == 'delete':
                cursor.execute("DELETE FROM clientes_articulos WHERE empresa = %s AND articulo = %s AND precio = %s;", (empresa, partes[1].strip(), partes[2].strip()))
            elif partes[0].strip() == 'update':
                if archivo_key in request.files:
                    imagen = request.files[archivo_key].read()
                    if imagen:
                        cursor.execute("UPDATE clientes_articulos SET articulo = %s, precio = %s, descripcion = %s, imagen = %s WHERE empresa = %s AND articulo = %s AND precio = %s", (articulo_nombre, precio, descripcion, imagen, empresa, partes[1].strip(), partes[2].strip()))
                else:
                    cursor.execute("UPDATE clientes_articulos SET articulo = %s, precio = %s, descripcion = %s WHERE empresa = %s AND articulo = %s AND precio = %s;", (articulo_nombre, precio, descripcion, empresa, partes[1].strip(), partes[2].strip()))
            elif partes[0].strip() == 'insert':
                if archivo_key in request.files:
                    imagen = request.files[archivo_key].read()
                    if imagen:
                        cursor.execute("INSERT INTO clientes_articulos (empresa, articulo, precio, descripcion, imagen, vendido, orden) VALUES (%s, %s, %s, %s, %s, %s, %s)", (empresa, articulo_nombre, precio, descripcion, imagen, 0, siguiente_orden))
                        if siguiente_orden > 0:
                            siguiente_orden += 1
                else:
                    cursor.execute("INSERT INTO clientes_articulos (empresa, articulo, precio, descripcion, imagen, vendido, orden) VALUES (%s, %s, %s, %s, %s, %s, %s)", (empresa, articulo_nombre, precio, descripcion, None, 0, siguiente_orden))
                    if siguiente_orden > 0:
                        siguiente_orden += 1
    db.connection.commit()
    cursor.close()
    return jsonify({'status': 'success'})

@app.route('/descargar/contrato', methods=['GET', 'POST'])
@login_required
def descargarContrato():
    empresa = request.form['bajar_contrato']
    cursor = db.connection.cursor()
    cursor.execute("SELECT contrato from clientes where empresa = %s", (empresa,))
    archivo = cursor.fetchone()
    cursor.close()
    if not archivo or not archivo[0]:
        return "Contrato no encontrado", 404
    archivo_new = archivo[0]
    contenido_pdf = base64.b64decode(archivo_new)
    
    pdf_buffer = io.BytesIO(contenido_pdf)
    pdf_buffer.seek(0)
    
    nombre = f"Contrato de {empresa.upper().strip()}.pdf"
    
    # CORRECTO --> with open(nombre, 'wb') as f:
        #CORRECTO --> f.write(contenido_pdf)
    
    #return send_from_directory('.', 'archivo.pdf', as_attachment=True)
    
    # CORRECTO --> return send_file(os.path.abspath(nombre), as_attachment=True)
    
    #return send_file(pdf_buffer, as_attachment=True, attachment_filename = 'archivo.pdf', mimetype='application/pdf')
    
    return send_file(pdf_buffer, as_attachment=True, download_name=nombre, mimetype='application/pdf')

class User(UserMixin):
            def __init__ (self, username, password, fullname, rol):
                self.id = username
                self.password = password
                self.fullname = fullname
                self.rol = rol
        
@login_manager.user_loader
def load_user(user_id):
    cur = db.connection.cursor()
    cur.execute("SELECT * FROM auth WHERE user = %s", (user_id,))
    user_data = cur.fetchone()
    cur.close()
    if user_data:
        return User(user_data[0], user_data[1], user_data[2], user_data[3])

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST' and 'login_usuario' in request.form and 'login_contra' in request.form:
        usuario = request.form['login_usuario'].lower()
        contra = request.form['login_contra']
        
        cur = db.connection.cursor()
        cur.execute("USE administracion_los_andes")
        cur.execute("SELECT * FROM auth WHERE user = %s", (usuario,))
        user_data = cur.fetchone()

        if user_data and _password_matches(user_data[1], contra):
            user = User(user_data[0], user_data[1], user_data[2], user_data[3])
            login_user(user)
            cur.execute("insert into movimientos (mov, date_mov, agente) VALUES ('Inició sesión.', now(), %s)", (current_user.fullname,))
            db.connection.commit()
            cur.close()
            return redirect(url_for('dashboard'))
        cur.close()
        error = "Usuario o contraseña incorrectos."
    return (render_template('auth/login.html', error=error))

@app.route('/me', methods=['GET'])
@login_required
def me():
    u = session.get('user')
    if not u:
        u = {
            "id": current_user.id,
            "user": getattr(current_user, "username", None) or getattr(current_user, "user", None),
            "fullname": getattr(current_user, "fullname", None),
        }
    return jsonify(u), 200

@app.route('/dashboard')
@login_required
def dashboard():
    cursor = db.connection.cursor()
    cursor.execute("SELECT empresa, clasificacion, visible from clientes order by empresa asc;")
    empresas = cursor.fetchall()
    empresas_categoria_invalida = [
        empresa for empresa in empresas
        if not empresa[1] or empresa[1].strip().upper() not in VALID_EMPRESA_CATEGORIAS_SET
    ]
    #cursor.execute(f"SELECT DATE_FORMAT(fecha, '%d %M'), empresa, nombre, telefono, motivo, tareas.tarea, email, direccion, registros.tarea, fecha, hora_tarea, cast(hora_tarea as unsigned) AS hora FROM registros JOIN tareas ON tareas.idtarea = registros.tarea WHERE fecha_tarea = current_date AND pregunta is null AND estado = 'registro' AND agente = '{current_user.fullname}' AND registros.tarea in (select tarea from registros where tarea = 0 or tarea = 3 or tarea = 4 or tarea = 5 or tarea = 6 or tarea = 8 or tarea = 9 or tarea = 10 or tarea = 11 or tarea = 12 or tarea = 13 or tarea = 14 or tarea = 15 or tarea = 16 or tarea = 17 or tarea = 18 or tarea = 20 or tarea = 25 or tarea = 26) ORDER BY hora;")
    if current_user.fullname.upper() in ["DAHIANA GALVIS", "CELESTE ROBLES"]:
        filtro_agente = "agente IN ('DAHIANA GALVIS', 'CELESTE ROBLES')"
    else:
        filtro_agente = f"agente = '{current_user.fullname}'"
    cursor.execute(f"""
                   SELECT 
    DATE_FORMAT(idtarea, '%d %M') AS fecha_formateada, 
    NULL AS empresa, 
    NULL AS nombre, 
    NULL AS telefono, 
    titulo AS motivo, 
    descripcion AS tarea, 
    NULL AS email, 
    NULL AS direccion, 
    NULL AS tarea_id, 
    idtarea AS fecha, 
    hora_rec AS hora, 
    CAST(hora_rec AS unsigned) AS hora_entero, 
    prioridades.prioridad, 
    'RECORDATORIO' AS origen,
    preaviso AS preaviso,
    CONCAT(fecha_rec, ' ', hora_rec) AS fechahoy
FROM 
    recordatorios 
JOIN 
    prioridades ON prioridades.idprioridades = recordatorios.prioridad 
WHERE 
    fecha_rec = current_date 
    AND realizada = 0 
    AND {filtro_agente}

UNION ALL

SELECT 
    DATE_FORMAT(fecha, '%d %M'), 
    empresa, 
    nombre, 
    telefono, 
    motivo, 
    tareas.tarea, 
    email, 
    direccion, 
    registros.tarea AS tarea_id, 
    fecha, 
    DATE_FORMAT(CAST(hora_tarea AS TIME), '%h:%i %p') AS hora,
    CAST(hora_tarea AS unsigned) AS hora_entero, 
    NULL AS prioridad,
    'REGISTRO' as origen,
    NULL as preaviso,
    NULL as fechahoy
FROM 
    registros 
JOIN 
    tareas ON tareas.idtarea = registros.tarea 
WHERE 
    fecha_tarea = current_date 
    AND pregunta IS NULL 
    AND estado = 'registro' 
    AND {filtro_agente}
    AND registros.tarea IN (
        0, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 20, 25, 26, 21, 34
    )
ORDER BY 
    hora_entero ASC,
    prioridad ASC;
                   """)
    pendiente = cursor.fetchall()
    #cursor.execute(f"select DATE_FORMAT(fecha, '%d %M'), empresa, nombre, telefono, motivo, tareas.tarea, email, direccion, registros.tarea, fecha, hora_tarea, cast(hora_tarea as unsigned) as hora, DATE_FORMAT(fecha_tarea, '%d %M %Y'), datediff(current_date(), fecha_tarea) as dias, fecha_tarea from registros JOIN tareas ON registros.tarea = tareas.idtarea where (fecha_tarea < current_date() or fecha_tarea is null) and agente = '{current_user.fullname}' and estado = 'registro' and registros.tarea in (select tarea from registros where tarea = 0 or tarea = 3 or tarea = 4 or tarea = 5 or tarea = 6 or tarea = 8 or tarea = 9 or tarea = 10 or tarea = 11 or tarea = 12 or tarea = 13 or tarea = 14 or tarea = 15 or tarea = 16 or tarea = 17 or tarea = 18 or tarea = 20 or tarea = 25 or tarea = 26) ORDER BY dias, hora, fecha asc;")
    cursor.execute(f"""
    SELECT 
    DATE_FORMAT(idtarea, '%d %M') AS fecha_formateada, 
    NULL AS empresa, 
    NULL AS nombre, 
    NULL AS telefono, 
    titulo AS motivo, 
    descripcion AS tarea, 
    NULL AS email, 
    NULL AS direccion, 
    NULL AS tarea_id, 
    idtarea AS fecha, 
    hora_rec AS hora, 
    CAST(hora_rec AS unsigned) AS hora_entero, 
    DATE_FORMAT(fecha_rec, '%d %M %Y') AS fechahoy,
    DATEDIFF(current_date(), fecha_rec) AS dias,  
    fecha_rec AS fecha_tarea,
    prioridades.prioridad, 
    'RECORDATORIO' AS origen,
    preaviso AS preaviso,
    CONCAT(fecha_rec, ' ', hora_rec) AS fechahoy_hora
FROM 
    recordatorios 
JOIN 
    prioridades ON prioridades.idprioridades = recordatorios.prioridad 
WHERE 
    (fecha_rec < current_date OR fecha_rec IS NULL)
    AND realizada = 0 
    AND {filtro_agente}

UNION ALL

SELECT 
    DATE_FORMAT(fecha, '%d %M'), 
    empresa, 
    nombre, 
    telefono, 
    motivo, 
    tareas.tarea, 
    email, 
    direccion, 
    registros.tarea AS tarea_id, 
    fecha, 
    DATE_FORMAT(CAST(hora_tarea AS TIME), '%h:%i %p') AS hora,
    CAST(hora_tarea AS unsigned) AS hora_entero, 
    DATE_FORMAT(fecha_tarea, '%d %M %Y'), 
    DATEDIFF(current_date(), fecha_tarea) AS dias, 
    fecha_tarea,
    NULL AS prioridad,
    'REGISTRO' AS origen,
    NULL AS preaviso,
    CONCAT(fecha, ' ', hora_tarea) AS fecha_hoy
FROM 
    registros 
JOIN 
    tareas ON registros.tarea = tareas.idtarea 
WHERE 
    (fecha_tarea < current_date OR fecha_tarea IS NULL)
    AND {filtro_agente}
    AND estado = 'registro' 
    AND registros.tarea IN (0, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 20, 25, 26, 21, 34)

ORDER BY 
    dias ASC, hora_entero ASC, prioridad ASC;
    """)
    atrasados = cursor.fetchall()
    cursor.execute("SELECT fullname from auth order by fullname")
    agentes = cursor.fetchall()
    cursor.execute("SELECT * from tareas")
    tareas = cursor.fetchall()
    cursor.execute("select CASE WHEN fecha_1 = current_date() THEN 'CUOTA 1' WHEN fecha_2 = current_date() THEN 'CUOTA 2' WHEN fecha_3 = current_date() THEN 'CUOTA 3' WHEN fecha_4 = current_date() THEN 'CUOTA 4' END AS cuota, CASE WHEN fecha_1 = current_date() THEN acuerdo_1 WHEN fecha_2 = current_date() THEN acuerdo_2 WHEN fecha_3 = current_date() THEN acuerdo_3 WHEN fecha_4 = current_date() THEN acuerdo_4 END AS pago, LPAD( idhoja, 8, '0'), nombre, telefono, servicio, objeto, notapago, idfecha, empresa FROM hojas WHERE fecha_1 = CURRENT_DATE() OR fecha_2 = current_date() or fecha_3 = current_date or fecha_4 = current_date();")
    vencehoy = cursor.fetchall()
    cursor.execute("SELECT 'CUOTA 1' AS cuota, fecha_1 AS vencimiento, acuerdo_1 AS pago, LPAD( idhoja, 8, '0'), nombre, telefono, servicio, objeto, notapago, datediff(current_date(), fecha_1) as diferencia, idfecha, empresa, DATE_FORMAT(fecha_1, '%d %M %Y') FROM hojas where fecha_1 < CURRENT_DATE() UNION ALL SELECT 'CUOTA 2' AS cuota, fecha_2 AS vencimiento, acuerdo_2 AS pago, LPAD( idhoja, 8, '0'), nombre, telefono, servicio, objeto, notapago, datediff(current_date(), fecha_2) as diferencia, idfecha, empresa, DATE_FORMAT(fecha_2, '%d %M %Y') FROM hojas where fecha_2 < CURRENT_DATE() UNION ALL SELECT 'CUOTA 3' AS cuota, fecha_3 AS vencimiento, acuerdo_3 AS pago, LPAD( idhoja, 8, '0'), nombre, telefono, servicio, objeto, notapago, datediff(current_date(), fecha_3) as diferencia, idfecha, empresa, DATE_FORMAT(fecha_3, '%d %M %Y') FROM hojas where fecha_3 < CURRENT_DATE() UNION ALL SELECT 'CUOTA 4' AS cuota, fecha_4 AS vencimiento, acuerdo_4 AS pago, LPAD( idhoja, 8, '0'), nombre, telefono, servicio, objeto, notapago, datediff(current_date(), fecha_4) as diferencia, idfecha, empresa, DATE_FORMAT(fecha_4, '%d %M %Y') FROM hojas where fecha_4 < CURRENT_DATE() order by diferencia;")
    vencidos = cursor.fetchall()
    cursor.execute("SELECT 'CUOTA 1' AS cuota, fecha_1 AS vencimiento, acuerdo_1 AS pago, LPAD( idhoja, 8, '0'), nombre, telefono, servicio, objeto, notapago, datediff(fecha_1, current_date()) as diferencia, idfecha, empresa, DATE_FORMAT(fecha_1, '%d %M %Y') FROM hojas where datediff(fecha_1, current_date()) > 0 and datediff(fecha_1, current_date()) < 6 UNION ALL SELECT 'CUOTA 2' AS cuota, fecha_2 AS vencimiento, acuerdo_2 AS pago, LPAD( idhoja, 8, '0'), nombre, telefono, servicio, objeto, notapago, datediff(fecha_2, current_date()) as diferencia, idfecha, empresa, DATE_FORMAT(fecha_2, '%d %M %Y') FROM hojas where datediff(fecha_2, current_date()) > 0 and datediff(fecha_2, current_date()) < 6 UNION ALL SELECT 'CUOTA 3' AS cuota, fecha_3 AS vencimiento, acuerdo_3 AS pago, LPAD( idhoja, 8, '0'), nombre, telefono, servicio, objeto, notapago, datediff(fecha_3, current_date()) as diferencia, idfecha, empresa, DATE_FORMAT(fecha_3, '%d %M %Y') FROM hojas where datediff(fecha_3, current_date()) > 0 and datediff(fecha_3, current_date()) < 6 UNION ALL SELECT 'CUOTA 4' AS cuota, fecha_4 AS vencimiento, acuerdo_4 AS pago, LPAD( idhoja, 8, '0'), nombre, telefono, servicio, objeto, notapago, datediff(fecha_4, current_date()) as diferencia, idfecha, empresa, DATE_FORMAT(fecha_4, '%d %M %Y') FROM hojas where datediff(fecha_4, current_date()) > 0 and  datediff(fecha_4, current_date()) < 6 order by diferencia;")
    porvencer = cursor.fetchall()
    dias = ("Domingo", "Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado")
    nombre_dia_hoy = f'{dias[int(dt.date.today().strftime("%w"))]} {dt.date.today().strftime("%d")}'
    pendiente_tareas = tuple(row for row in pendiente if row[13] == 'REGISTRO')
    pendiente_recordatorios = tuple(row for row in pendiente if row[13] == 'RECORDATORIO')
    atrasados_tareas = tuple(row for row in atrasados if row[16] == 'REGISTRO')
    atrasados_recordatorios = tuple(row for row in atrasados if row[16] == 'RECORDATORIO')
    return render_template('dashboard.html', tareas=tareas, agentes=agentes, pendiente=pendiente, pendiente_tareas=pendiente_tareas, pendiente_recordatorios=pendiente_recordatorios, empresas=empresas, vencehoy=vencehoy, vencidos=vencidos, porvencer=porvencer, dia_hoy = dt.date.today(), nombre_dia_hoy=nombre_dia_hoy, atrasados=atrasados, atrasados_tareas=atrasados_tareas, atrasados_recordatorios=atrasados_recordatorios, empresas_categoria_invalida=empresas_categoria_invalida)

@app.route('/pagos/eliminarpago', methods=['GET', 'POST'])
@login_required
def eliminarPago():
    idpago = request.form.get('idpago')
    nombre = request.form.get('nombre')
    telefono = request.form.get('telefono')
    total = request.form.get('total')
    cursor = db.connection.cursor()
    cursor.execute("DELETE from pagos WHERE idpagos = %s;", (idpago,))
    cursor.execute("INSERT INTO movimientos (mov, date_mov, agente, nombre, telefono, datonuevo) VALUES ('Eliminó un pago del sistema.', now(), %s, %s, %s, %s)", (current_user.fullname, nombre, telefono, f"$ {total}"))
    db.connection.commit()
    cursor.close()
    return jsonify({'status': 'success'})

@app.route('/pagos/registrarpago', methods=['GET', 'POST'])
@login_required
def registrarPago():
    pago_condicional = request.form.get('pago_condicional')
    empresa = request.form.get('empresa')
    motivo = request.form.get('motivo')
    nombre = request.form.get('nombre')
    fecha_pago = request.form.get('fecha_pago')
    forma_pago = request.form.get('forma_pago')
    pago = request.form.get('pago')
    agente = current_user.fullname
    telefono = ''
    cursor = db.connection.cursor()
    if pago_condicional == 'hoja':
        fecha_vencimiento = request.form.get('fecha_vencimiento')
        idhoja = request.form.get('idhoja')
        telefono = request.form.get('telefono')
        cuota = motivo[6] if motivo and len(motivo) > 6 else ''
        if cuota not in ('1', '2', '3', '4'):
            cursor.close()
            return jsonify({'status': 'error', 'message': 'Cuota inválida'}), 400
        cursor.execute('INSERT INTO pagos (empresa, motivo, idhoja, cliente, telefono, fecha_vencimiento, fecha_pago, forma_pago, pago, agente) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)', (empresa, motivo, idhoja, nombre, telefono, fecha_vencimiento, fecha_pago, forma_pago, pago, agente))
        cursor.execute(f'UPDATE hojas SET acuerdo_{cuota} = null, interes_{cuota} = null, fecha_{cuota} = null WHERE idhoja = %s', (idhoja,))
        cursor.execute("UPDATE hojas SET total = total - %s WHERE idhoja = %s and cantidad is null", (pago, idhoja))
    elif pago_condicional == 'recordatorio':
        fecha_vencimiento = request.form.get('fecha_vencimiento')
        idrecordatorio = request.form.get('idrecordatorio')
        telefono_sn = request.form.get('telefono') or ''
        for n in telefono_sn:
            if n.isdigit():
                telefono = telefono+n
        cursor.execute('INSERT INTO pagos (empresa, motivo, cliente, telefono, fecha_vencimiento, fecha_pago, forma_pago, pago, agente, idrecordatorio) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)', (empresa, motivo, nombre, telefono, fecha_vencimiento, fecha_pago, forma_pago, pago, agente, idrecordatorio))
        cursor.execute("DELETE FROM recordatorios WHERE idrecordatorio = %s", (idrecordatorio,))
    elif pago_condicional == 'nuevo':
        telefono_sn = request.form.get('telefono') or ''
        for n in telefono_sn:
            if n.isdigit():
                telefono = telefono+n
        nombre = nombre.strip().upper()
        motivo = motivo.strip().upper()
        empresa = empresa.strip().upper()
        cursor.execute('INSERT INTO pagos (empresa, motivo, cliente, telefono, fecha_pago, forma_pago, pago, agente) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)', (empresa, motivo, nombre, telefono, fecha_pago, forma_pago, pago, agente))
    else:
        cursor.close()
        return jsonify({'status': 'error', 'message': 'Tipo de pago inválido'}), 400
    cursor.execute("INSERT INTO movimientos (mov, date_mov, agente, nombre, telefono, datonuevo) VALUES ('Registró un pago.', now(), %s, %s, %s, %s)", (agente, nombre, telefono, f"{motivo}. $ {pago}"))
    db.connection.commit()
    cursor.close()
    return jsonify({'status': 'success'})

@app.route('/pagos', methods=['GET', 'POST'])
@login_required
def pagos():
    cursor = db.connection.cursor()
    fecha_inicial = None
    fecha_final = None
    if request.method == 'POST':
        mes = request.form['cambiar_mes']
        if mes == 'entrefechas':
            meses = ("Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre")
            fecha_inicial = request.form['fecha_inicial']
            fecha_final = request.form['fecha_final']
            cursor.execute(f"SELECT LPAD(idhoja, 8, '0'), empresa, nombre, telefono, servicio, objeto, CASE WHEN fecha_1 BETWEEN '{fecha_inicial}' and '{fecha_final}' THEN acuerdo_1 ELSE null END as '1', CASE WHEN fecha_2 BETWEEN '{fecha_inicial}' and '{fecha_final}' THEN acuerdo_2 ELSE null END as '2', CASE WHEN fecha_3 BETWEEN '{fecha_inicial}' and '{fecha_final}' THEN acuerdo_3 ELSE null END as '3', CASE WHEN fecha_4 BETWEEN '{fecha_inicial}' and '{fecha_final}' THEN acuerdo_4 ELSE null END as '4', COALESCE(CASE WHEN fecha_1 BETWEEN '{fecha_inicial}' and '{fecha_final}' THEN acuerdo_1 ELSE 0 END,0)+COALESCE(CASE WHEN fecha_2 BETWEEN '{fecha_inicial}' and '{fecha_final}' THEN acuerdo_2 ELSE 0 END,0)+COALESCE(CASE WHEN fecha_3 BETWEEN '{fecha_inicial}' and '{fecha_final}' THEN acuerdo_3 ELSE 0 END,0)+COALESCE(CASE WHEN fecha_4 BETWEEN '{fecha_inicial}' and '{fecha_final}' THEN acuerdo_4 ELSE 0 END,0) as total, TRIM(CONCAT(CASE WHEN fecha_1 BETWEEN '{fecha_inicial}' and '{fecha_final}' THEN 'CUOTA 1' ELSE '' END,' ', CASE WHEN fecha_2 BETWEEN '{fecha_inicial}' and '{fecha_final}' THEN 'CUOTA 2' ELSE '' END, ' ',CASE WHEN fecha_3 BETWEEN '{fecha_inicial}' and '{fecha_final}' THEN 'CUOTA 3' ELSE '' END, ' ',CASE WHEN fecha_4 BETWEEN '{fecha_inicial}' and '{fecha_final}' THEN 'CUOTA 4' ELSE '' END)) as formateado from hojas where (COALESCE(acuerdo_1, 0)+COALESCE(acuerdo_2, 0)+COALESCE(acuerdo_3, 0)+COALESCE(acuerdo_4, 0) != 0) and (fecha_1 BETWEEN '{fecha_inicial}' and '{fecha_final}' or fecha_2 BETWEEN '{fecha_inicial}' and '{fecha_final}' or fecha_3 BETWEEN '{fecha_inicial}' and '{fecha_final}' or fecha_4 BETWEEN '{fecha_inicial}' and '{fecha_final}');")
            impagos = cursor.fetchall()
            cursor.execute(f"select idpagos, empresa, motivo, LPAD( idhoja, 8, '0'), cliente, telefono, date_format(fecha_vencimiento, '%d %M %Y'), date_format(fecha_pago, '%d %M %Y'), LOWER(forma_pago), pago, agente from pagos where fecha_pago BETWEEN '{fecha_inicial}' and '{fecha_final}' order by fecha_pago desc, idpagos desc;")
            fecha_inicial = f"{int(fecha_inicial[8]+fecha_inicial[9])} de {meses[int(fecha_inicial[5]+fecha_inicial[6])-1]} de {fecha_inicial[0]+fecha_inicial[1]+fecha_inicial[2]+fecha_inicial[3]}"
            fecha_final = f"{int(fecha_final[8]+fecha_final[9])} de {meses[int(fecha_final[5]+fecha_final[6])-1]} de {fecha_final[0]+fecha_final[1]+fecha_final[2]+fecha_final[3]}"
        else:
            cursor.execute(f"SELECT LPAD(idhoja, 8, '0'), empresa, nombre, telefono, servicio, objeto, CASE WHEN month(fecha_1) = {mes[5]+mes[6]} and year(fecha_1) = {mes[0]+mes[1]+mes[2]+mes[3]} THEN acuerdo_1 ELSE null END as '1', CASE WHEN month(fecha_2) = {mes[5]+mes[6]} and year(fecha_2) = {mes[0]+mes[1]+mes[2]+mes[3]} THEN acuerdo_2 ELSE null END as '2', CASE WHEN month(fecha_3) = {mes[5]+mes[6]} and year(fecha_3) = {mes[0]+mes[1]+mes[2]+mes[3]} THEN acuerdo_3 ELSE null END as '3', CASE WHEN month(fecha_4) = {mes[5]+mes[6]} and year(fecha_4) = {mes[0]+mes[1]+mes[2]+mes[3]} THEN acuerdo_4 ELSE null END as '4', COALESCE(CASE WHEN month(fecha_1) = {mes[5]+mes[6]} and year(fecha_1) = {mes[0]+mes[1]+mes[2]+mes[3]} THEN acuerdo_1 ELSE 0 END,0)+COALESCE(CASE WHEN month(fecha_2) = {mes[5]+mes[6]} and year(fecha_2) = {mes[0]+mes[1]+mes[2]+mes[3]} THEN acuerdo_2 ELSE 0 END,0)+COALESCE(CASE WHEN month(fecha_3) = {mes[5]+mes[6]} and year(fecha_3) = {mes[0]+mes[1]+mes[2]+mes[3]} THEN acuerdo_3 ELSE 0 END,0)+COALESCE(CASE WHEN month(fecha_4) = {mes[5]+mes[6]} and year(fecha_4) = {mes[0]+mes[1]+mes[2]+mes[3]} THEN acuerdo_4 ELSE 0 END,0) as total, TRIM(CONCAT(CASE WHEN month(fecha_1) = {mes[5]+mes[6]} and year(fecha_1) = {mes[0]+mes[1]+mes[2]+mes[3]} THEN 'CUOTA 1' ELSE '' END,' ', CASE WHEN month(fecha_2) = {mes[5]+mes[6]} and year(fecha_2) = {mes[0]+mes[1]+mes[2]+mes[3]} THEN 'CUOTA 2' ELSE '' END, ' ',CASE WHEN month(fecha_3) = {mes[5]+mes[6]} and year(fecha_3) = {mes[0]+mes[1]+mes[2]+mes[3]} THEN 'CUOTA 3' ELSE '' END, ' ',CASE WHEN month(fecha_4) = {mes[5]+mes[6]} and year(fecha_4) = {mes[0]+mes[1]+mes[2]+mes[3]} THEN 'CUOTA 4' ELSE '' END)) as formateado from hojas where (COALESCE(acuerdo_1, 0)+COALESCE(acuerdo_2, 0)+COALESCE(acuerdo_3, 0)+COALESCE(acuerdo_4, 0) != 0) and ((month(fecha_1) = {mes[5]+mes[6]} and year(fecha_1) = {mes[0]+mes[1]+mes[2]+mes[3]}) or (month(fecha_2) = {mes[5]+mes[6]} and year(fecha_2) = {mes[0]+mes[1]+mes[2]+mes[3]}) or (month(fecha_3) = {mes[5]+mes[6]} and year(fecha_3) = {mes[0]+mes[1]+mes[2]+mes[3]}) or (month(fecha_4) = {mes[5]+mes[6]} and year(fecha_4) = {mes[0]+mes[1]+mes[2]+mes[3]}));")
            impagos = cursor.fetchall()
            cursor.execute(f"select idpagos, empresa, motivo, LPAD( idhoja, 8, '0'), cliente, telefono, date_format(fecha_vencimiento, '%d %M %Y'), date_format(fecha_pago, '%d %M %Y'), LOWER(forma_pago), pago, agente from pagos where month(fecha_pago) = {mes[5]+mes[6]} and year(fecha_pago) = {mes[0]+mes[1]+mes[2]+mes[3]} order by fecha_pago desc, idpagos desc;")
    else:
        cursor.execute(f"SELECT LPAD(idhoja, 8, '0'), empresa, nombre, telefono, servicio, objeto, CASE WHEN month(fecha_1) = {dt.date.today().strftime('%m')} THEN acuerdo_1 ELSE null END as '1', CASE WHEN month(fecha_2) = {dt.date.today().strftime('%m')} THEN acuerdo_2 ELSE null END as '2', CASE WHEN month(fecha_3) = {dt.date.today().strftime('%m')} THEN acuerdo_3 ELSE null END as '3', CASE WHEN month(fecha_4) = {dt.date.today().strftime('%m')} THEN acuerdo_4 ELSE null END as '4', COALESCE(CASE WHEN month(fecha_1) = {dt.date.today().strftime('%m')} THEN acuerdo_1 ELSE 0 END,0)+COALESCE(CASE WHEN month(fecha_2) = {dt.date.today().strftime('%m')} THEN acuerdo_2 ELSE 0 END,0)+COALESCE(CASE WHEN month(fecha_3) = {dt.date.today().strftime('%m')} THEN acuerdo_3 ELSE 0 END,0)+COALESCE(CASE WHEN month(fecha_4) = {dt.date.today().strftime('%m')} THEN acuerdo_4 ELSE 0 END,0) as total, TRIM(CONCAT(CASE WHEN month(fecha_1) = {dt.date.today().strftime('%m')} THEN 'CUOTA 1' ELSE '' END,' ', CASE WHEN month(fecha_2) = {dt.date.today().strftime('%m')} THEN 'CUOTA 2' ELSE '' END, ' ',CASE WHEN month(fecha_3) = {dt.date.today().strftime('%m')} THEN 'CUOTA 3' ELSE '' END, ' ',CASE WHEN month(fecha_4) = {dt.date.today().strftime('%m')} THEN 'CUOTA 4' ELSE '' END)) as formateado from hojas where (COALESCE(acuerdo_1, 0)+COALESCE(acuerdo_2, 0)+COALESCE(acuerdo_3, 0)+COALESCE(acuerdo_4, 0) != 0) and (month(fecha_1) = {dt.date.today().strftime('%m')} or month(fecha_2) = {dt.date.today().strftime('%m')} or month(fecha_3) = {dt.date.today().strftime('%m')} or month(fecha_4) = {dt.date.today().strftime('%m')});")
        impagos = cursor.fetchall()
        cursor.execute(f"select idpagos, empresa, motivo, LPAD(idhoja, 8, '0'), cliente, telefono, date_format(fecha_vencimiento, '%d %M %Y'), date_format(fecha_pago, '%d %M %Y'), LOWER(forma_pago), pago, agente from pagos where month(fecha_pago) = {dt.date.today().strftime('%m')} and year(fecha_pago) = {dt.date.today().strftime('%Y')} order by fecha_pago desc, idpagos desc;")
        mes = f"{dt.date.today().strftime('%Y')}-{dt.date.today().strftime('%m')}"
    pagos = cursor.fetchall()
    suma = 0
    sumaimpagos = 0
    for i in range(0,len(pagos)):
        suma = suma+float(pagos[i][9])
    for p in range(0,len(impagos)):
        sumaimpagos = sumaimpagos+float(impagos[p][10])
    cursor.execute("SELECT empresa from clientes order by empresa asc;")
    empresas = cursor.fetchall()
    cursor.close()
    return render_template('pagos.html', pagos=pagos, empresas=empresas, hoy=dt.date.today(), mes=mes, suma=suma,fecha_inicial=fecha_inicial, fecha_final   =fecha_final, impagos=impagos, sumaimpagos = sumaimpagos)
    
@app.route('/usuarios', methods=['GET', 'POST'])
@login_required
def usuarios():
    cursor = db.connection.cursor()
    sql = "SELECT * FROM auth;"
    cursor.execute(sql)
    tablas = cursor.fetchall()
    cursor.close()
    return render_template('usuarios.html', tablas=tablas)


@app.route('/movimientos', methods=['GET', 'POST'])
@login_required
def movimientos():
    cursor = db.connection.cursor()
    fecha = request.args.get('fecha', None)
    search = request.args.get('search', '')
    tablas = []
    agentes = []
    rows_per_page = 20
    page = int(request.args.get('page', 1))
    offset = (page - 1) * rows_per_page
    query = "SELECT mov, DATE_FORMAT(date_mov, '%%d %%M %%Y • %%h:%%i %%p') AS formatted_date, agente, nombre, telefono, datonuevo FROM movimientos"
    filters = []
    params = []
    
    if fecha:
        filters.append("DATE(date_mov) = %s")
        params.append(fecha)
    
    if search:
        filters.append("(mov LIKE %s OR agente LIKE %s OR nombre LIKE %s OR telefono LIKE %s OR datonuevo LIKE %s)")
        search_param = f"%{search}%"
        params.extend([search_param, search_param, search_param, search_param, search_param])
        
    if filters:
        query += " WHERE " + " AND ".join(filters)
    query += " ORDER BY date_mov DESC LIMIT %s OFFSET %s"
    params.extend([rows_per_page, offset])
    
    cursor.execute(query, params)
    tablas = cursor.fetchall()
    total_query = "SELECT COUNT(*) from movimientos"
    
    if filters:
        total_query += " WHERE " + " AND ".join(filters)
        
    cursor.execute(total_query, params[:-2])
    total_records = cursor.fetchone()[0]
    total_pages = (total_records + rows_per_page -1) // rows_per_page
    
    cursor.execute("SELECT agente FROM movimientos WHERE agente IS NOT NULL GROUP BY agente;")
    agentes = cursor.fetchall()
    
    cursor.close()
    
    return render_template('movimientos.html', tablas=tablas, fecha=fecha, agentes=agentes, current_page=page, total_pages=total_pages, search=search)

@app.route('/recordatorios', methods=['GET', 'POST'])
@login_required
def recordatorios():
    mes_actual = datetime.now().month
    cursor = db.connection.cursor()
    cursor.execute("SELECT fullname from auth order by fullname")
    agentes = cursor.fetchall()
    cursor.execute(f"SELECT idtarea, titulo, descripcion, hora_rec, prioridades.prioridad, realizada, preaviso, CONCAT(fecha_rec, ' ', hora_rec) FROM recordatorios JOIN prioridades ON prioridades.idprioridades = recordatorios.prioridad WHERE agente = '{current_user.fullname}' AND fecha_rec = current_date() order by hora_rec ASC, recordatorios.prioridad DESC;")
    rec_hoy = cursor.fetchall()
    cursor.execute(f"SELECT idtarea, titulo, descripcion, hora_rec, prioridades.prioridad, realizada, preaviso, CONCAT(fecha_rec, ' ', hora_rec), DATEDIFF(current_date, fecha_rec), month(fecha_rec), DATE_FORMAT(fecha_rec, '%d %M') FROM recordatorios JOIN prioridades ON prioridades.idprioridades = recordatorios.prioridad WHERE agente = '{current_user.fullname}' AND fecha_rec < current_date() AND year(fecha_rec) = year(current_date) order by fecha_rec DESC, hora_rec ASC, recordatorios.prioridad DESC;")
    rec_atrasados = cursor.fetchall()
    cursor.execute(f"SELECT idtarea, titulo, descripcion, hora_rec, prioridades.prioridad, realizada, preaviso, CONCAT(fecha_rec, ' ', hora_rec), DATEDIFF(fecha_rec, current_date), month(fecha_rec), DATE_FORMAT(fecha_rec, '%d %M') FROM recordatorios JOIN prioridades ON prioridades.idprioridades = recordatorios.prioridad WHERE agente = '{current_user.fullname}' AND fecha_rec > current_date() order by fecha_rec ASC, hora_rec ASC, recordatorios.prioridad DESC;")
    rec_futuros = cursor.fetchall()
    cursor.close()
    return render_template('recordatorios.html', rec_hoy=rec_hoy, agentes=agentes, rec_atrasados=rec_atrasados, mes_actual=mes_actual, rec_futuros=rec_futuros)

@app.route("/inspeccion", methods=['GET', 'POST'])  
@app.route('/registros', methods=['GET', 'POST'])
@login_required
def registros():
    
    cursor = db.connection.cursor()
    empresa = None
    if request.method == 'GET':
        
        cursor.execute("""
                SELECT COUNT(*) AS total_registros
    FROM (
        WITH duplicados_telefonos AS (
            SELECT telefono 
            FROM registros 
            WHERE telefono != '' 
            GROUP BY telefono 
            HAVING COUNT(DISTINCT nombre) > 1
        )
        SELECT DISTINCT
            registros.empresa, 
            registros.agente, 
            registros.nombre, 
            registros.telefono, 
            registros.email, 
            registros.motivo,  
            registros.tarea AS tarea_registro, -- Alias para evitar duplicado
            DATE_FORMAT(registros.fecha, '%d %M %Y • %T') AS fecha_formateada, 
            CAST(registros.fecha AS char) AS fecha_char, 
            tareas.tarea AS tarea_descripcion, -- Alias para evitar duplicado
            registros.fecha_tarea, 
            registros.hora_tarea, 
            registros.nota_rechazo, 
            registros.direccion, 
            tareas.color, 
            CASE WHEN hojas.idfecha IS NOT NULL THEN 1 ELSE 0 END AS existe, 
            DATE_FORMAT(fecha_tarea, '%d %M %Y') AS fecha_tarea_formateada, 
            perfil 
        FROM 
            registros
        JOIN 
            tareas ON tareas.idtarea = registros.tarea 
        LEFT JOIN 
            hojas ON registros.fecha = hojas.idfecha 
        JOIN 
            duplicados_telefonos ON registros.telefono = duplicados_telefonos.telefono
        WHERE 
            registros.estado = 'registro'
    ) AS subconsulta;
            """)
        repetidos = cursor.fetchone()[0]
        
        #cursor.execute("select COUNT(*) from registros join tareas on registros.tarea = tareas.idtarea where (tareas.tarea = 'INSTALACIÓN PROGRAMADA' or tareas.tarea = 'INSPECCIÓN PROGRAMADA' or  tareas.tarea = 'YA INSTALÓ' or tareas.tarea = 'INSPECCIÓN REALIZADA') and (nombre NOT LIKE '% %' or direccion = '')")
        cursor.execute("""
                       SELECT COUNT(*) AS total_registros
    FROM (
        SELECT 
            registros.empresa, 
            registros.agente, 
            registros.nombre, 
            registros.telefono, 
            registros.email, 
            registros.motivo, 
            registros.tarea, 
            DATE_FORMAT(registros.fecha, '%d %M %Y • %T') AS fecha_formateada, 
            CAST(registros.fecha AS CHAR) AS fecha_char, 
            tareas.tarea AS descripcion_tarea, 
            registros.fecha_tarea, 
            registros.hora_tarea, 
            registros.nota_rechazo, 
            registros.direccion, 
            tareas.color, 
            CASE WHEN hojas.idfecha IS NOT NULL THEN 1 ELSE 0 END AS existe, 
            DATE_FORMAT(fecha_tarea, '%d %M %Y') AS fecha_tarea_formateada, 
            perfil
        FROM 
            registros
        JOIN 
            tareas ON registros.tarea = tareas.idtarea
        LEFT JOIN 
            hojas ON registros.fecha = hojas.idfecha
        WHERE 
            tareas.tarea IN (
                'INSTALACIÓN PROGRAMADA', 
                'INSPECCIÓN PROGRAMADA', 
                'YA INSTALÓ', 
                'INSPECCIÓN REALIZADA'
            )
            AND (
                registros.nombre NOT LIKE '% %' 
                OR registros.direccion = ''
            )
    ) AS subconsulta;
                       """)
        faltantes = cursor.fetchone()[0]
        
        fechaunica = ''
        fecha_inicial = ''
        fecha_final = ''
        fecha_final = ''
        editar_telefono = 'SI'
        categoria = 'fecha'
        cursor.execute("select tareas.tarea from registros join tareas on registros.tarea = tareas.idtarea where registros.estado = 'registro' group by tareas.tarea order by tareas.tarea")
        tareas_empresa = cursor.fetchall()
        

        return render_template('registros.html')
        
    if request.method == 'POST':  
        cursor.execute(f"SELECT tareas.tarea FROM registros join tareas on registros.tarea = tareas.idtarea where estado = 'registro' and empresa = '{empresa}' group by registros.tarea order by registros.tarea")
        tareas_empresa = cursor.fetchall()
        cursor.execute("SELECT COUNT(*) FROM registros WHERE estado = 'registro';")
        mostrados = cursor.fetchone()[0]
        cursor.execute("SELECT DISTINCT registros.empresa, registros.agente, registros.nombre, registros.telefono, registros.email, registros.motivo, registros.tarea, DATE_FORMAT(registros.fecha, '%d %M %Y • %T'), CAST(registros.fecha AS char), tareas.tarea, registros.fecha_tarea, registros.hora_tarea, registros.nota_rechazo, registros.direccion, tareas.color, CASE WHEN hojas.idfecha IS NOT NULL THEN 1 ELSE 0 END AS existe, DATE_FORMAT(fecha_tarea, '%d %M %Y'), perfil FROM registros JOIN tareas ON tareas.idtarea = registros.tarea LEFT JOIN hojas ON registros.fecha = hojas.idfecha WHERE registros.estado = 'registro' ORDER BY registros.fecha DESC;")
        tablas = cursor.fetchall()
        cursor.execute("SELECT agente from registros where agente is not null group by agente;")
        agentes_purgados = cursor.fetchall()
        cursor.execute("SELECT fullname from auth order by fullname asc")
        agentes = cursor.fetchall()
        cursor.execute("select * from tareas")
        tareas = cursor.fetchall()
        cursor.execute("SELECT empresa from clientes order by empresa asc;")
        empresas = cursor.fetchall()
        cursor.execute("SELECT LPAD( idhoja, 8, '0'), CAST(idfecha AS char), replace(nombre, ' ','_'), replace(idfecha, ':', ''), firmado from hojas where idfecha is not null group by idfecha;")
        pdfs = cursor.fetchall()
        db.connection.commit()
        cursor.execute("select LPAD( idhoja+1, 8, '0') from hojas where cantidad is null order by idhoja desc limit 1;")
        ultimahoja = cursor.fetchone()
        cursor.close()
        #end_time = time.time()
        #print(f"tiempo ejecucion: {end_time - start_time}")
        return jsonify({
        'tablas': tablas,
        'agentes': agentes,
        'tareas': tareas,
        'empresas': empresas,
        'mostrados': mostrados,
        'tareas_empresa': tareas_empresa,
        'pdfs': pdfs,
        'ultimahoja': ultimahoja,
        'agentes_purgados': agentes_purgados
    })

def dibujar_firmas_footer(canvas, doc):
    """Dibuja las líneas de firma en el pie de cada página."""
    width, height = A4
    canvas.saveState()

    y = 40

    canvas.setFont("Helvetica", 9)

    canvas.drawCentredString(width * 0.25, y + 12, "_________________________")
    canvas.drawCentredString(width * 0.25, y, "Firma Técnico Responsable")

    canvas.drawCentredString(width * 0.75, y + 12, "_________________________")
    canvas.drawCentredString(width * 0.75, y, "Firma y Sello Cliente")

    canvas.restoreState()


@app.route('/hoja_de_inspeccion/generarpdf', methods=['GET', 'POST'])
@login_required
def generarPdf():
    addMapping("Helvetica-Bold", 1, 0, "Helvetica-Bold")
    idregistro = request.form
    existe = idregistro['existe']
    idfecha = idregistro['idfecha']
    
    cursor = db.connection.cursor()
    if existe == 'si':
        cursor.execute(f"""SELECT
            DAY(fecha_emision),
            DATE_FORMAT(fecha_emision, '%%M'),
            YEAR(fecha_emision),
            LPAD(idhoja, 8, '0'),
            nombre,
            direccion,
            telefono,
            servicio,
            objeto,
            notas,
            total,
            enganche,
            tipopago,
            acuerdo_1,
            interes_1,
            DATE_FORMAT(fecha_1, '%%d %%M %%Y'),
            acuerdo_2,
            interes_2,
            DATE_FORMAT(fecha_2, '%%d %%M %%Y'),
            acuerdo_3,
            interes_3,
            DATE_FORMAT(fecha_3, '%%d %%M %%Y'),
            acuerdo_4,
            interes_4,
            DATE_FORMAT(fecha_4, '%%d %%M %%Y'),
            notapago,
            mapa
        FROM hojas
        WHERE idfecha = %s
          AND cantidad IS NULL;""", (idfecha,))
        tabla = cursor.fetchall()
        if not tabla[0][13] and not tabla[0][16] and not tabla[0][19] and not tabla[0][22]:
            cursor.execute("""UPDATE hojas
                              SET tipopago = ""
                              WHERE idfecha = %s and cantidad is null;""", (idfecha,))
            db.connection.commit()
            cursor.execute(f"""SELECT
        DAY(fecha_emision),
        DATE_FORMAT(fecha_emision, '%%M'),
        YEAR(fecha_emision),
        LPAD(idhoja, 8, '0'),
        nombre,
        direccion,
        telefono,
        servicio,
        objeto,
        notas,
        total,
        enganche,
        tipopago,
        acuerdo_1,
        interes_1,
        DATE_FORMAT(fecha_1, '%%d %%M %%Y'),
        acuerdo_2,
        interes_2,
        DATE_FORMAT(fecha_2, '%%d %%M %%Y'),
        acuerdo_3,
        interes_3,
        DATE_FORMAT(fecha_3, '%%d %%M %%Y'),
        acuerdo_4,
        interes_4,
        DATE_FORMAT(fecha_4, '%%d %%M %%Y'),
        notapago,
        mapa
    FROM hojas
    WHERE idfecha = %s
      AND cantidad IS NULL;""", (idfecha,))
            tabla = cursor.fetchall()
    else:
        datos = json.loads(idregistro['datos'])
        archivo = request.files['mapa']


        if archivo and archivo.filename:

            img = Image.open(archivo.stream)

            if img.mode not in ('RGB', 'L'):
                img = img.convert('RGB')

            MAX_WIDTH, MAX_HEIGHT = 1240, 1750
            img.thumbnail((MAX_WIDTH, MAX_HEIGHT), Image.LANCZOS)

            img_bytes = io.BytesIO()
            img.save(img_bytes, format='JPEG', optimize=True, quality=75)
            img_bytes.seek(0)
            contenido_mapa = img_bytes.read()
        else:
            contenido_mapa = None 


        cursor.execute("select LPAD( idhoja+1, 8, '0') from hojas where cantidad is null order by idhoja desc limit 1;")
        ultimahoja = cursor.fetchone()
        cursor.execute("""INSERT INTO hojas (idhoja, idfecha, fecha_emision, nombre, direccion, telefono, empresa,
                                             mapa, servicio, objeto, notas, total, enganche, notapago)
                          VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                       (ultimahoja[0], idfecha, dt.date.today(),
                        datos[0].strip().upper(), datos[1].upper().strip(), datos[2].strip(),
                        datos[3].upper().strip(), contenido_mapa,
                        '', '', '', 0, 0, ''))
        db.connection.commit()

        cursor.execute(f"""select DAY(current_date()), DATE_FORMAT(current_date(), '%%M'), YEAR(current_date()),
                                  LPAD( idhoja, 8, '0'), nombre, direccion, telefono, servicio, objeto, notas,
                                  total, enganche, tipopago,
                                  '_______________', '', '',
                                  '_______________', '', '',
                                  '_______________', '', '',
                                  '_______________', '', '',
                                  notapago, mapa
                           from hojas
                           where idfecha = %s and cantidad is null;""", (idfecha,))
        tabla = cursor.fetchall()
        
    saldo_restante = float(tabla[0][10] - tabla[0][11])
    pdf_filename = f"static/hojas/HOJA_{tabla[0][3].strip()}_{tabla[0][4].upper().strip().replace(' ','_')}_{idfecha.replace(':','')}.pdf"

    # Dejamos espacio extra abajo para el footer de firmas
    doc = SimpleDocTemplate(
        pdf_filename,
        pagesize=A4,
        leftMargin=15,
        rightMargin=15,
        topMargin=15,
        bottomMargin=70,  # espacio para firmas
        title=f"HOJA DE INSPECCIÓN N°{tabla[0][3]} - {tabla[0][4].strip()}"
    )
    
    estilo_normal = ParagraphStyle(name='Normal', fontName='Helvetica', leading=14, textColor=colors.black, alignment=TA_LEFT)
    estilo_bold_italic = ParagraphStyle(name='BoldItalic', parent=estilo_normal, fontName='Helvetica-BoldOblique',
                                        fontSize=10, textColor=colors.black, alignment=TA_CENTER,
                                        spaceBefore=10, spaceAfter=10, leading=14)
    estilo_bold = ParagraphStyle(name='Bold', fontName='Helvetica-Bold', parent=estilo_normal, leading=14,
                                 textColor=colors.black, alignment=TA_LEFT)
    estilo_grande = ParagraphStyle(name="Grande", fontName="Helvetica-Bold", fontSize=18,
                                   alignment=TA_CENTER, leading=10)
    
    estilo_tabla1 = TableStyle([
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('SPAN', (0, 0), (2, 0)),
        ('BACKGROUND', (0,0), (2,0), colors.lightblue),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0,0), (-1, -1), 'MIDDLE')
    ])
    
    estilo_tabla2 = TableStyle([
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0,0), (-1, -1), 'MIDDLE'),
        ('SPAN', (0, 1), (1, 1))
    ])
    
    estilo_tabla3 = TableStyle([
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT')
    ])
    
    estilo_tabla4 = TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP')
    ])
    
    estilo_tabla_materiales = TableStyle([
        ('GRID', (0,0), (-1,-1), 1, colors.black),
        ('VALIGN', (0,0), (-1,-1), "MIDDLE"),
        ('BACKGROUND', (0,0), (2,0), colors.lemonchiffon)
    ])
    
    estilo_tabla_acuerdos = TableStyle([
        ('SPAN', (0,0), (1,0)),
        ('SPAN', (0,2), (1,2)),
        ('SPAN', (0,3), (1,3)),
        ('SPAN', (0,4), (1,4)),
        ('SPAN', (0,5), (1,5)),
        ('SPAN', (0,6), (1,6)),
        ('BACKGROUND', (0,3), (1,6), colors.gainsboro),
        ('VALIGN', (0,1), (1,1), "TOP")
    ])
    
    estilo_tabla_firmas = TableStyle([
        ('SPAN', (0, 2), (1, 2)),
        ('SPAN', (0, 3), (1, 3)),
        ('SPAN', (0, 4), (1, 4))
    ])

    contenido = []

    # Encabezado fecha/emisión
    datos_tabla1 = [
        [Paragraph("<para align=center><b>FECHA DE EMISIÓN</b></para>", estilo_bold)],
        [Paragraph("<para align=center><b>DÍA</b></para>", estilo_bold),
         Paragraph("<para align=center><b>MES</b></para>", estilo_bold),
         Paragraph("<para align=center><b>AÑO</b></para>", estilo_bold)],
        [tabla[0][0], tabla[0][1], tabla[0][2]]
    ]
    
    datos_tabla_principal = [
        [RLImage("static/img/portada_hoja_inspeccion.png", width=200, height=80),
         Table(datos_tabla1, style=estilo_tabla1)]
    ]
    
    contenido.append(Table(datos_tabla_principal))
    contenido.append(Spacer(1, 5))
    contenido.append(Paragraph(f"ORDEN DE SERVICIOS N° - {tabla[0][3]}", estilo_grande))

    datos_tabla2 = [
        [Paragraph(f"<b>Nombre:</b> {tabla[0][4]}",  estilo_normal),
         Paragraph(f"<b>Teléfono:</b> {tabla[0][6]}", estilo_normal)],
        [Paragraph(f"<b>Dirección:</b> {tabla[0][5]}", estilo_normal)]
    ]
    contenido.append(Spacer(1, 20))
    contenido.append(Table(datos_tabla2, style=estilo_tabla2))
    contenido.append(Spacer(1, 5))
    
    if existe == 'si':
        if tabla[0][8] != "CCTV" and tabla[0][8] != "INTERNET":
            contenido.append(Paragraph(f"Otro: {tabla[0][8]}", estilo_bold))
            contenido.append(Spacer(1, 5))

    servicio = [
        [Paragraph("MANTENIMIENTO PREVENTIVO", estilo_bold), ""],
        [Paragraph("INSTALACIÓN", estilo_bold), ""],
        [Paragraph("MANTENIMIENTO CORRECTIVO", estilo_bold), ""],
        [Paragraph("INSPECCIÓN", estilo_bold), ""]
    ]
    objeto = [
        [Paragraph("CCTV", estilo_bold), ""],
        [Paragraph("INTERNET", estilo_bold), ""],
        [Paragraph("Otro", estilo_bold), ""]
    ]
    
    if tabla[0][7] == "MANTENIMIENTO PREVENTIVO":
        servicio[0][1] = RLImage("static/img/seleccionador-check.png", width=15, height=15)
    elif tabla[0][7] == "INSTALACIÓN":
        servicio[1][1] = RLImage("static/img/seleccionador-check.png", width=15, height=15)
    elif tabla[0][7] == "MANTENIMIENTO CORRECTIVO":
        servicio[2][1] = RLImage("static/img/seleccionador-check.png", width=15, height=15)
    elif tabla[0][7] == "INSPECCIÓN":
        servicio[3][1] = RLImage("static/img/seleccionador-check.png", width=15, height=15)
    
    if existe == 'si':
        if tabla[0][8] == "CCTV":
            objeto[0][1] = RLImage("static/img/seleccionador-check.png", width=15, height=15)
        elif tabla[0][8] == "INTERNET":
            objeto[1][1] = RLImage("static/img/seleccionador-check.png", width=15, height=15)
        else:
            objeto[2][1] = RLImage("static/img/seleccionador-check.png", width=15, height=15)
    
    if existe != 'si':
        servicio[3][1] = RLImage("static/img/seleccionador-check.png", width=15, height=15)
        
    datos_tabla_servicios = [
        [Table(servicio, style=estilo_tabla3, colWidths=[235, 30]),
         Table(objeto, style=estilo_tabla3, colWidths=[235, 30])]
    ]
    contenido.append(Table(datos_tabla_servicios, style=estilo_tabla4))
    contenido.append(Spacer(1, 7))
    
    estilo_tabla_notas = TableStyle([
        ('GRID', (0,0), (-1,-1), 1, colors.black),
        ('VALIGN', (0,0), (-1,-1), "MIDDLE"),
        ('BACKGROUND', (0,0), (0,0), colors.lemonchiffon)
    ])
    
    cursor.execute(f"SELECT cantidad, material from hojas where material is not null and idfecha = %s;", (idfecha,))
    materiales = cursor.fetchall()
    if materiales:
        datos_tabla_materiales = [
            [Paragraph("<para align=center><b>Cantidad</b></para>", estilo_bold),
             Paragraph("<para align=center><b>Materiales</b></para>", estilo_bold)]
        ]
        for material in materiales:
            fila = [
                Paragraph(str(material[0]), estilo_bold),
                Paragraph(material[1], estilo_bold)
            ]
            datos_tabla_materiales.append(fila)
        contenido.append(Table(datos_tabla_materiales, style=estilo_tabla_materiales, colWidths=[60, 495]))
        contenido.append(Spacer(1, 10))
        if tabla[0][9]:
            datos_tabla_notas = [
                [Paragraph("<para align=center><b>Notas técnicas</b></para>", estilo_bold)],
                [Paragraph(f"{tabla[0][9]}", estilo_bold)]
            ]
            contenido.append(Table(datos_tabla_notas, style=estilo_tabla_notas))
            contenido.append(Spacer(1, 10))
    else:
        datos_tabla_materiales = [
            [Paragraph("<para align=center><b>Cantidad</b></para>", estilo_bold),
             Paragraph("<para align=center><b>Materiales</b></para>", estilo_bold)],
            [],[],[],[],[],[],[]
        ]
        datos_tabla_notas = [
            [Paragraph("<para align=center><b>Notas técnicas</b></para>", estilo_bold)],
            [],[],[],[]
        ]
        contenido.append(Table(datos_tabla_materiales, style=estilo_tabla_materiales, colWidths=[60, 495]))
        contenido.append(Spacer(1, 10))
        contenido.append(Table(datos_tabla_notas, style=estilo_tabla_notas))
        contenido.append(Spacer(1, 10))

    datos_tabla_pagos = [
        [f"PRECIO TOTAL: ${str(tabla[0][10])}"],
        [f"ENGANCHE: ${str(tabla[0][11])}"],
        [f"SALDO RESTANTE: ${str(saldo_restante)}"]
    ]
    datos_tabla_fechas = []
    
    if tabla[0][12]:
        if tabla[0][12] == 'totalidad':
            datos_tabla_fechas.append([Paragraph("ABONÓ EN SU TOTALIDAD", estilo_bold)])
        else:
            if tabla[0][13] or tabla[0][15]:
                if tabla[0][15]:
                    datos_tabla_fechas.append([Paragraph(f"PAGO #1: ${tabla[0][13]}. Vencimiento: {tabla[0][15]}", estilo_bold)])
                else:
                    datos_tabla_fechas.append([Paragraph(f"PAGO #1: ${tabla[0][13]}. No tiene asignada una fecha de vencimiento.", estilo_bold)])
            if tabla[0][16] or tabla[0][18]:
                if tabla[0][18]:
                    datos_tabla_fechas.append([Paragraph(f"PAGO #2: ${tabla[0][16]}. Vencimiento: {tabla[0][18]}", estilo_bold)])
                else:
                    datos_tabla_fechas.append([Paragraph(f"PAGO #2: ${tabla[0][16]}. No tiene asignada una fecha de vencimiento.", estilo_bold)])
            if tabla[0][19] or tabla[0][21]:
                if tabla[0][21]:
                    datos_tabla_fechas.append([Paragraph(f"PAGO #3: ${tabla[0][19]}. Vencimiento: {tabla[0][21]}", estilo_bold)])
                else:
                    datos_tabla_fechas.append([Paragraph(f"PAGO #3: ${tabla[0][19]}. No tiene asignada una fecha de vencimiento.", estilo_bold)])
            if tabla[0][22] or tabla[0][24]:
                if tabla[0][24]:
                    datos_tabla_fechas.append([Paragraph(f"PAGO #4: ${tabla[0][22]}. Vencimiento: {tabla[0][24]}", estilo_bold)])
                else:
                    datos_tabla_fechas.append([Paragraph(f"PAGO #4: ${tabla[0][22]}. No tiene asignada una fecha de vencimiento.", estilo_bold)])
    else:
        datos_tabla_fechas.append([Paragraph("NO SE HA CONFIRMADO NINGUNA FORMA DE PAGO", estilo_bold)])
        
    estilo_pequeno = ParagraphStyle(
        name='EstiloPequeno',
        fontSize=8,
        leading=10,
        parent=estilo_bold
    )
    
    tabla_acuerdos_pagos = [
        [Paragraph("<para align=center><b>Acuerdo de pago</b></para>", estilo_bold)],
        [Table(datos_tabla_pagos), Table(datos_tabla_fechas)],
        [Paragraph("En caso de que el cliente no cumpla con los pagos tenemos derecho a retirar los equipos instalados.", estilo_bold_italic)],
        [Paragraph("Términos de Garantía", estilo_pequeno)],
        [Paragraph("La garantía no cubre: Equipos con golpes o daños físicos. Cables dañados por causas externas. Fallas provocadas por variaciones o subidas de tensión eléctrica.", estilo_pequeno)],
        [Paragraph("Importante: Si el cliente modifica la contraseña del equipo, no nos responsabilizamos por su recuperación.", estilo_pequeno)],
        [Paragraph("Garantía por 6 meses (falla solo por problema de equipo)", estilo_pequeno)]
    ]
    contenido.append(Table(tabla_acuerdos_pagos, style=estilo_tabla_acuerdos))
    contenido.append(Spacer(1, 30))

    if tabla[0][26]:
        image_data = tabla[0][26]
        image = Image.open(io.BytesIO(image_data))


        if image.mode not in ('RGB', 'L'):
            image = image.convert('RGB')

        max_width = int(doc.width)

        page_width, page_height = A4
        max_height = int(page_height - doc.topMargin - doc.bottomMargin)

        width_ratio = max_width / image.width
        height_ratio = max_height / image.height
        resize_ratio = min(width_ratio, height_ratio, 1) 

        new_width = int(image.width * resize_ratio)
        new_height = int(image.height * resize_ratio)

        image = image.resize((new_width, new_height), Image.LANCZOS)

        img_byte_arr = io.BytesIO()
        image.save(img_byte_arr, format='JPEG', optimize=True, quality=80)
        img_byte_arr.seek(0)

        rl_image = RLImage(img_byte_arr, width=new_width, height=new_height)

        contenido.append(Spacer(1, 20))
        contenido.append(rl_image)

    doc.build(contenido,
              onFirstPage=dibujar_firmas_footer,
              onLaterPages=dibujar_firmas_footer)

    cursor.close()
    return {'respuesta': 'El pdf se creo correctamente', 'pdfName': pdf_filename}

@app.route('/hoja_de_inspeccion/firmar', methods=['GET'])
@login_required
def mostrar_firma_hoja():
    pdf_file = request.args.get('file')
    idfecha = request.args.get('idfecha')

    if not pdf_file :
         return "Faltan pdfilename", 400
    if not idfecha:
        return "Faltan fecha", 400

    cursor = db.connection.cursor()
    cursor.execute("SELECT firmado FROM hojas WHERE idfecha = %s AND cantidad IS NULL", (idfecha,))
    row = cursor.fetchone()
    cursor.close()

    if row and row[0] == 1:
        pdf_file_norm = pdf_file.lstrip("/")
        if not pdf_file_norm.startswith("static/"):
            pdf_file_norm = os.path.join("static", pdf_file_norm)
        pdf_url = "/" + pdf_file_norm
        return redirect(pdf_url)

    pdf_file_norm = pdf_file.lstrip("/")
    if not pdf_file_norm.startswith("static/"):
        pdf_file_norm = os.path.join("static", pdf_file_norm)
    pdf_url = "/" + pdf_file_norm

    return render_template(
        "firmar_hoja.html",
        pdf_url=pdf_url,
        pdf_file=pdf_file_norm,
        idfecha=idfecha
    )
 

@app.route('/hoja_de_inspeccion/firmar', methods=['POST'])
@login_required
def guardar_firma_hoja():
    data_url_tec = request.form.get('signature_tecnico')
    data_url_cli = request.form.get('signature_cliente')
    pdf_file = request.form.get('file')
    idfecha = request.form.get('idfecha')

    if not data_url_tec or not data_url_cli or not pdf_file or not idfecha:
        return "Faltan datos (firmas, file o idfecha)", 400

    pdf_file = pdf_file.lstrip("/")
    if not pdf_file.startswith("static/"):
        pdf_file = os.path.join("static", pdf_file)

    def decode_data_url(data_url):
        try:
            header, encoded = data_url.split(",", 1)
        except ValueError:
            raise ValueError("Formato de firma inválido")
        try:
            return base64.b64decode(encoded)
        except Exception:
            raise ValueError("No se pudo decodificar la firma")

    try:
        firma_tec_bytes = decode_data_url(data_url_tec)
        firma_cli_bytes = decode_data_url(data_url_cli)
    except ValueError as e:
        return str(e), 400

    pdf_path = os.path.join(current_app.root_path, pdf_file)

    if not os.path.exists(pdf_path):
        return f"El archivo PDF no existe: {pdf_file}", 404

    try:
        doc = fitz.open(pdf_path)

        for page in doc:
            page_width, page_height = page.rect.width, page.rect.height


            firma_width = page_width * 0.30
            firma_height = firma_width * 0.4
            y2 = page_height - 40   
            y1 = y2 - firma_height

            x1_tec = page_width * 0.15
            x2_tec = x1_tec + firma_width
            rect_tec = fitz.Rect(x1_tec, y1, x2_tec, y2)
            page.insert_image(rect_tec, stream=firma_tec_bytes)

            x1_cli = page_width * 0.55
            x2_cli = x1_cli + firma_width
            rect_cli = fitz.Rect(x1_cli, y1, x2_cli, y2)
            page.insert_image(rect_cli, stream=firma_cli_bytes)

        doc.saveIncr()
        doc.close()

        cursor = db.connection.cursor()
        cursor.execute("UPDATE hojas SET firmado = 1 WHERE idfecha = %s AND cantidad IS NULL", (idfecha,))
        db.connection.commit()
        cursor.close()

    except Exception as e:
        print("Error al firmar PDF:", e)
        return "Ocurrió un error al intentar firmar el PDF.", 500

    pdf_url = "/" + pdf_file.lstrip("/")
    return redirect(pdf_url)


@app.route('/pdf')
@login_required
def pdf():
    return render_template('pdf.html', pdf_filename="datos.pdf")

@app.route('/empresas/registrarllamada', methods=['GET', 'POST'])
@login_required
def registrarLlamada():
    if request.method == 'POST':
        empresa = request.form.get('empresa')
        nombre = (request.form.get('nombre') or '').strip().upper()
        telefono = _digits_only(request.form.get('telefono'))
        direccion = (request.form.get('direccion') or '').strip().upper()
        email = (request.form.get('email') or '').replace(' ', '').lower()
        nota = (request.form.get('nota') or '').replace('\n', '.').strip().upper()
        tarea = request.form.get('tarea') or '0'
        fechatarea = request.form.get('fechatarea') or ''
        fecha_tarea = fechatarea[:10] or None
        hora_tarea = fechatarea[11:] or None
        perfil = request.form.get('perfil')
        cursor = db.connection.cursor()
        cursor.execute(
            """
            INSERT INTO registros (empresa, agente, nombre, telefono, direccion, email, motivo, fecha, tarea, fecha_tarea, hora_tarea, estado, perfil, nota_rechazo)
            VALUES (%s, %s, %s, %s, %s, %s, %s, NOW(), %s, %s, %s, 'registro', %s, '')
            """,
            (empresa, current_user.fullname, nombre, telefono, direccion, email, nota, tarea, fecha_tarea, hora_tarea, perfil)
        )
        movimiento = 'Registró una llamada sin ninguna tarea asignada.' if str(tarea) == '0' else 'Registró una llamada.'
        registrar_movimiento(cursor, movimiento, nombre=nombre, telefono=telefono, datonuevo=nota)
        db.connection.commit()
        cursor.close()
        return jsonify({'status': 'success', 'redireccion': None})
    return Response(status=204)

@app.route('/motivos/nuevo', methods=['GET', 'POST'])
@login_required
def agregarMotivo():  
    nuevom = (request.form.get('nuevom') or '').strip().upper()
    cursor = db.connection.cursor()
    cursor.execute(f"INSERT INTO motivos VALUES ('{nuevom}')")
    db.connection.commit()
    cursor.close()
    return jsonify({'status': 'success'})

@app.route('/recordatorios/modificar/agente', methods=['GET', 'POST'])
@login_required
def cambiarAgenteRecordatorio():
    accion = request.form.get('accion')
    idfecha = request.form.get('idfecha')
    cursor = db.connection.cursor()
    cursor.execute("SELECT titulo, agente FROM recordatorios WHERE idtarea = %s", (idfecha,))
    recordatorio = cursor.fetchone()
    titulo = recordatorio[0] if recordatorio else None
    if accion == 'agente':
        nuevo = request.form.get('nuevo')
        cursor.execute("UPDATE recordatorios SET agente = %s WHERE idtarea = %s", (nuevo, idfecha))
        registrar_movimiento(cursor, 'Cambió el agente de un recordatorio.', datonuevo=f"{titulo or ''} -> {nuevo}")
    elif accion == 'realizado':
        cursor.execute("UPDATE recordatorios SET realizada = 1 WHERE idtarea = %s", (idfecha,))
        registrar_movimiento(cursor, 'Marcó un recordatorio como realizado.', datonuevo=titulo)
    elif accion == 'pendiente':
        cursor.execute("UPDATE recordatorios SET realizada = 0 WHERE idtarea = %s", (idfecha,))
        registrar_movimiento(cursor, 'Marcó un recordatorio como pendiente.', datonuevo=titulo)
    elif accion == 'eliminar':
        cursor.execute("DELETE FROM recordatorios WHERE idtarea = %s", (idfecha,))
        registrar_movimiento(cursor, 'Eliminó un recordatorio.', datonuevo=titulo)
    db.connection.commit()
    cursor.close()
    return jsonify({'status': 'success', 'accion': accion})

@app.route('/recordatorios/nuevo', methods=['GET', 'POST'])
@login_required
def nuevoRecordatorio():
    recordatorioid = request.form.get('recordatorioid')
    titulo = (request.form.get('titulo') or '').upper().strip()
    descripcion = (request.form.get('descripcion') or '').upper().strip()
    date = (request.form.get('fecha') or '').strip()
    if date:
        fecha = date[:10]
        hora = date[11:]
    else:
        fecha = None
        hora = None
    prioridad = request.form.get('prioridad')
    preaviso = request.form.get('preaviso')
    cursor = db.connection.cursor()
    if recordatorioid:
        cursor.execute(
            "UPDATE recordatorios SET titulo = %s, descripcion = %s, fecha_rec = %s, hora_rec = %s, prioridad = %s, preaviso = %s WHERE idtarea = %s",
            (titulo, descripcion, fecha, hora, prioridad, preaviso, recordatorioid)
        )
        instruccion = 'Modificó un recordatorio.'
    else:
        cursor.execute("INSERT INTO recordatorios VALUES (NOW(), %s, %s, %s, %s, %s, 0, %s, %s)", (titulo, descripcion, fecha, hora, prioridad, current_user.fullname, preaviso))
        instruccion = 'Creó un recordatorio.'
    registrar_movimiento(cursor, instruccion, datonuevo=titulo)
    db.connection.commit()
    cursor.close()
    return jsonify({'status': 'success', 'recordatorioid': recordatorioid})

@app.route('/motivos/eliminar', methods=['GET', 'POST'])
@login_required
def eliminarMotivo(): 
    eliminarm = request.form.get('eliminarm')  
    cursor = db.connection.cursor()
    cursor.execute(f"DELETE FROM motivos WHERE razon = '{eliminarm}';")
    db.connection.commit()
    cursor.close()
    return jsonify({'status': 'success'})

@app.route('/registros/editarregistro/actualizar', methods=['GET', 'POST'])
@login_required
def actualizarRegistro():
    redireccion = None
    if request.method == 'POST':
        cursor = db.connection.cursor()
        data = request.get_json(silent=True) or {}
        datonuevo = (data.get('datonuevo') or '').strip().upper()
        idfecha = data.get('idfecha')
        accion = data.get('accion')
        redireccion = data.get('redireccion')
        nombre = data.get('nombre')
        telefono = data.get('telefono')

        if accion == 'empresa':
            cursor.execute("UPDATE registros SET empresa = %s WHERE fecha = %s AND estado = 'registro'", (datonuevo, idfecha))
            registrar_movimiento(cursor, 'Cambió la empresa.', nombre=nombre, telefono=telefono, datonuevo=datonuevo)
        elif accion == 'agente':
            cursor.execute("UPDATE registros SET agente = %s WHERE fecha = %s AND estado = 'registro'", (datonuevo, idfecha))
            registrar_movimiento(cursor, 'Cambió de agente.', nombre=nombre, telefono=telefono, datonuevo=datonuevo)
        elif accion == 'nombre':
            cursor.execute("UPDATE registros SET nombre = %s WHERE estado = 'registro' AND fecha = %s", (datonuevo, idfecha))
            registrar_movimiento(cursor, 'Cambió el nombre.', nombre=nombre, telefono=telefono, datonuevo=datonuevo)
        elif accion == 'telefono':
            telefono = _digits_only(datonuevo)
            cursor.execute("UPDATE registros SET telefono = %s WHERE fecha = %s", (telefono, idfecha))
            cursor.execute("UPDATE movimientos SET telefono = %s WHERE telefono = %s", (telefono, idfecha))
            registrar_movimiento(cursor, 'Cambió el teléfono.', nombre=nombre, telefono=telefono, datonuevo=telefono)
        elif accion == 'direccion':
            cursor.execute("UPDATE registros SET direccion = %s WHERE estado = 'registro' AND fecha = %s", (datonuevo, idfecha))
            registrar_movimiento(cursor, 'Cambió la dirección.', nombre=nombre, telefono=telefono, datonuevo=datonuevo)
        elif accion == 'email':
            email = datonuevo.lower().strip()
            cursor.execute("UPDATE registros SET email = %s WHERE estado = 'registro' AND fecha = %s", (email, idfecha))
            registrar_movimiento(cursor, 'Cambió el email.', nombre=nombre, telefono=telefono, datonuevo=email)
        elif accion == 'nota':
            cursor.execute("UPDATE registros SET motivo = %s WHERE fecha = %s AND estado = 'registro'", (datonuevo, idfecha))
            registrar_movimiento(cursor, 'Cambió la nota de la llamada.', nombre=nombre, telefono=telefono, datonuevo=datonuevo)
        elif accion == 'razon de desinteres':
            cursor.execute("UPDATE registros SET tarea = 2, nota_rechazo = %s WHERE fecha = %s AND estado = 'registro'", (datonuevo, idfecha))
            registrar_movimiento(cursor, 'Cambió la tarea del registro. NO LE INTERESÓ.', nombre=nombre, telefono=telefono, datonuevo=datonuevo)
        elif accion == 'telefono sin registrar':
            telefono = _digits_only(datonuevo)
            cursor.execute("UPDATE registros SET telefono = %s WHERE fecha = %s", (telefono, idfecha))
            registrar_movimiento(cursor, 'Agregó el número de teléfono.', nombre=nombre, telefono=telefono, datonuevo=telefono)
        else:
            datonuevo = datonuevo.replace('\n', ' ') if datonuevo else ''
            fecha_tarea = accion[:10] if accion else None
            hora_tarea = accion[11:16] if accion and len(accion) >= 16 else None
            cursor.execute(
                "UPDATE registros SET motivo = %s, tarea = %s, fecha_tarea = %s, hora_tarea = %s WHERE fecha = %s AND estado = 'registro'",
                (datonuevo, redireccion, fecha_tarea, hora_tarea, idfecha)
            )
            registrar_movimiento(cursor, 'Realizó cambios en la tarea y su fecha.', nombre=nombre, telefono=telefono, datonuevo=datonuevo)
            redireccion = None
        db.connection.commit()
        cursor.close()
    return jsonify({'status': 'success', 'redireccion': redireccion})

@app.route('/cotizacion', methods=['GET', 'POST'])
@login_required
def enviarCotizacion():
    if request.method == 'POST':
        nombre = request.form['nombre'].upper()
        email = request.form['email'].lower()
        fecha = request.form['fecha']
        cotizacion = request.form['cotizacion'].upper()
        totalcotizacion = request.form['cotizaciontotal']
        #TODO CONFIGURAR PARA ENVIAR CORREO
        port = 587
        smtp_server = "smtp.gmail.com"
        sender_email = ""
        receiver_email = email
        password = ""
        message = f"""
        Subject: Cotización - Los Andes

        {nombre} desde el equipo de ventas de Los Andes le agradecemos por comunicarse y estar interesado por nuestros servicios.
        A continuación le enviamos una cotización solicitada y especialmente adaptada por un agente para que usted pueda tener la experiencia deseada y que sumamente satisfecho contratando nuestros servicios.
        
        {cotizacion}
        El precio final de esta cotización sería de ${totalcotizacion}
        
        No dude en aprovechar este precio especial ya que es por tiempo limitado.
        Estamos a su servicio. Un coordial saludo.
        
        Los Andes.
        """
        context = ssl.create_default_context()
        with smtplib.SMTP(smtp_server, port) as server:
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
            server.login(sender_email, password)
            server.sendmail(sender_email, receiver_email, message)
        
        cursor = db.connection.cursor()
        cursor.execute(f"SELECT idtarea from tareas where tarea = 'COTIZACIÓN ENVIADA'")
        cotizacion_enviada = cursor.fetchone()
        cursor.execute('select cast(substring(date_add(current_time(), interval -5 hour), 1, 2) as unsigned);')
        hora_actual = cursor.fetchone()
        cursor.execute(f"UPDATE registros SET nombre = '{nombre}', email = '{email}', cotizacion = '{cotizacion}', cotizaciontotal = {totalcotizacion}, fecha_tarea = current_date(), tarea = {cotizacion_enviada[0]}, hora_tarea =  '{hora_actual[0]}:00 h' where fecha = '{fecha}' and estado = 'registro';")
        #cursor.execute(f"insert into movimientos (mov, date_mov) VALUES ('{current_user.fullname} envío una cotización de ${totalcotizacion} a {email} del cliente {nombre}', now())")
        db.connection.commit()
        cursor.close()
    return Response(status=204)

@app.route('/tareas', methods=['GET', 'POST'])
@login_required
def tareas():
    cursor = db.connection.cursor()
    cursor.execute("SELECT * from tareas where idtarea!= 0 order by idtarea asc")
    tareas = cursor.fetchall()
    return render_template('tareas.html', tareas=tareas)

@app.route('/tareas/altatarea', methods=['GET', 'POST'])
@login_required
def altaTarea():
    if request.method == 'POST':
        tarea  = request.form['tarea'].upper().replace('\n','').strip()
        cursor = db.connection.cursor()
        cursor.execute(f"insert into tareas (tarea) values ('{tarea}');")
        registrar_movimiento(cursor, 'Agregó una nueva tarea al sistema.', datonuevo=tarea)
        db.connection.commit()
        cursor.close()
        return redirect(url_for('tareas'))
    return Response(status=204)

@app.route('/tareas/eliminartarea', methods=['GET', 'POST'])
@login_required
def bajaTarea():
    if request.method == 'POST':
        idtarea  = request.form['eliminar']
        tarea = request.form['desc_tarea'].strip()
        cursor = db.connection.cursor()
        cursor.execute(f"update registros set tarea = 0 where tarea = {idtarea} and estado = 'registro';")
        cursor.execute(f"delete from tareas where idtarea = {idtarea};")
        registrar_movimiento(cursor, 'Eliminó una tarea del sistema.', datonuevo=tarea)
        db.connection.commit()
        cursor.close()
        return redirect(url_for('tareas'))
    return Response(status=204)

@app.route('/tareas/editartarea', methods=['GET', 'POST'])
@login_required
def modTarea():
    if request.method == 'POST':
        idtarea = request.form['idtarea']
        tareanueva = request.form['tareanueva'].replace('\n','').strip().upper()
        cursor = db.connection.cursor()
        cursor.execute(f"update tareas set tarea = '{tareanueva}' where idtarea = {idtarea};")
        registrar_movimiento(cursor, 'Cambió una tarea del sistema.', datonuevo=tareanueva)
        db.connection.commit()
        cursor.close()
        return redirect(url_for('tareas'))
    return Response(status=204)

@app.route('/hojas/imagenes/<string:idhoja>')
@login_required
def mostrar_mapa(idhoja):
    cursor = db.connection.cursor()
    cursor.execute(f"SELECT mapa FROM hojas WHERE idhoja = {idhoja} and cantidad is null;")
    imagen_data = cursor.fetchone()[0]
    if imagen_data:
        return send_file(BytesIO(imagen_data), mimetype='image/jpeg')



@app.route('/hoja_de_inspeccion', methods=['GET', 'POST'])
@login_required
def hoja():
    if request.method == 'POST':
        fecha = request.form.get('eliminar')
        cursor = db.connection.cursor()
        cursor.execute(f"SELECT count(*) from hojas where idfecha = '{fecha}' and cantidad is null and material is null group by idfecha;")
        condicional = cursor.fetchone()        
        materiales = None
        n_cuotas = 0
        if condicional == None:
            condicional = 0
        else:
            condicional = int(condicional[0])
        if condicional != 0:
            cursor.execute(f"SELECT LPAD( idhoja, 8, '0') from hojas where idfecha = '{fecha}' and cantidad is null and material is null;")
            n_hoja = cursor.fetchone()
            cursor.execute(f"SELECT fecha_emision, nombre, direccion, telefono, servicio, objeto, notas, total, enganche, total-enganche, idfecha, tipopago, acuerdo_1, interes_1, fecha_1, acuerdo_2, interes_2, fecha_2, acuerdo_3, interes_3, fecha_3, acuerdo_4, interes_4, fecha_4, notapago, COALESCE(acuerdo_1, 0)+COALESCE(acuerdo_2, 0)+COALESCE(acuerdo_3, 0)+COALESCE(acuerdo_4, 0), empresa, mapa from hojas where idfecha = '{fecha}' and cantidad is null and material is null;")
            hoja = cursor.fetchone()
            cursor.execute(f"SELECT count(*) from hojas where idfecha = '{fecha}' and cantidad is not null and material is not null")
            n_materiales = cursor.fetchone()
            n_materiales = n_materiales[0]
            cursor.execute(f"SELECT cantidad, material from hojas where idfecha = '{fecha}' and cantidad is not null and material is not null")
            materiales = cursor.fetchall()
            
            cursor.execute(f"select count(acuerdo_1)+count(acuerdo_2)+count(acuerdo_3)+count(acuerdo_4) from hojas where idfecha = '{fecha}' and cantidad is null and material is null;")
            n_cuotas = cursor.fetchone()
            n_cuotas = n_cuotas[0]
        else:
            empresa = request.form['empresa']
            cursor.execute("SELECT LPAD( idhoja+1, 8, '0') from hojas where cantidad is null and material is null order by idhoja desc limit 1;")
            n_hoja = cursor.fetchone()
            n_materiales = 0
            cursor.execute(f"SELECT current_date(), nombre, direccion, telefono, '', '', '', 0, 0, '', fecha, '', '', '', '','','','','','','','','','','','', '{empresa}', null from registros where fecha = '{fecha}' and estado = 'registro';")
            hoja = cursor.fetchone()
            
        if hoja is not None:
            hoja = list(hoja)
            mapa_bytes = hoja[-1]          # último campo
            if isinstance(mapa_bytes, (bytes, bytearray)):
                hoja[-1] = base64.b64encode(mapa_bytes).decode("ascii")  # string base64
            hoja = tuple(hoja)

        cursor.close()
        return jsonify({"condicional":condicional, "hoja":hoja, "materiales":materiales, "n_hoja":n_hoja, "n_materiales":n_materiales, "n_cuotas":n_cuotas})
        #return render_template('hojainspeccion.html', condicional=condicional, hoja=hoja, materiales=materiales, n_hoja=n_hoja, n_materiales=n_materiales, n_cuotas=n_cuotas)
    return Response(status=204)

@app.route('/hoja_de_inspeccion/guardar', methods=['POST'])
@login_required
def guardar_en_mysql():
    data = request.form
    #tabla_data = data['materiales']
    #datos_data = data['datos']
    tabla_data = json.loads(data['materiales'])
    datos_data = json.loads(data['datos'])
    #accion_data = data['accion']
    accion_data = json.loads(data['accion'])
    telefono_sn = datos_data[5]
    telefono = ''
    for n in telefono_sn:
        if n.isdigit():
            telefono = telefono+n
    cursor = db.connection.cursor()
    for r in range (12, 24):
        if datos_data[r] == '':
            datos_data[r] = None
    movimiento = "creó una nueva"
    
    condicional_mapa = data['condicional_mapa']
    if condicional_mapa == 'nada':
        cursor.execute("UPDATE hojas SET fecha_emision = %s, nombre = %s, direccion = %s, telefono = %s, servicio = %s, objeto = %s, notas = %s, total = %s, enganche = %s, tipopago = %s, acuerdo_1 = %s, interes_1 = %s, fecha_1 = %s, acuerdo_2 = %s, interes_2 = %s, fecha_2 = %s, acuerdo_3 = %s, interes_3 = %s, fecha_3 = %s, acuerdo_4 = %s, interes_4 = %s, fecha_4 = %s, notapago = %s, empresa = %s WHERE idhoja = %s and idfecha = %s and cantidad is null", (datos_data[2],datos_data[3].upper().strip(), datos_data[4].upper().strip(), telefono, datos_data[6], datos_data[7].upper().strip(), datos_data[8].upper().strip(), datos_data[9], datos_data[10], datos_data[11], datos_data[12], datos_data[13], datos_data[14], datos_data[15], datos_data[16], datos_data[17], datos_data[18], datos_data[19], datos_data[20], datos_data[21], datos_data[22], datos_data[23], datos_data[24].strip().upper(), datos_data[25].strip().upper(), datos_data[0], datos_data[1]))
        cursor.execute(f"DELETE from hojas where idhoja = '{datos_data[0]}' and idfecha = '{datos_data[1]}' and cantidad is not null")
    elif condicional_mapa == 'eliminar':
        if accion_data == 'actualizar':
            cursor.execute(f"DELETE from hojas where idhoja = '{datos_data[0]}' and idfecha = '{datos_data[1]}'")
            movimiento = "actualizó la"
        cursor.execute("INSERT INTO hojas (idhoja, idfecha, fecha_emision, nombre, direccion, telefono, servicio, objeto, notas, total, enganche, tipopago, acuerdo_1, interes_1, fecha_1, acuerdo_2, interes_2, fecha_2, acuerdo_3, interes_3, fecha_3, acuerdo_4, interes_4, fecha_4, notapago, empresa) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)", (datos_data[0], datos_data[1], datos_data[2], datos_data[3].upper().strip(), datos_data[4].upper().strip(), telefono, datos_data[6], datos_data[7].upper().strip(), datos_data[8].upper().strip(), datos_data[9], datos_data[10], datos_data[11], datos_data[12], datos_data[13], datos_data[14], datos_data[15], datos_data[16], datos_data[17], datos_data[18], datos_data[19], datos_data[20], datos_data[21], datos_data[22], datos_data[23], datos_data[24].strip().upper(), datos_data[25].strip().upper()))
        cursor.execute("INSERT INTO pagos (empresa, motivo, idhoja, cliente, telefono, fecha_vencimiento, fecha_pago, forma_pago, pago, agente) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)", (datos_data[25].strip().upper(), 'ENGANCHE', datos_data[0], datos_data[3].upper().strip(), telefono, datos_data[2], datos_data[2], datos_data[26].upper().strip(), datos_data[10], current_user.fullname))
    else:
        if accion_data == 'actualizar':
            cursor.execute(f"DELETE from hojas where idhoja = '{datos_data[0]}' and idfecha = '{datos_data[1]}'")
            movimiento = "actualizó la"
        archivo = request.files['mapa']
        contenido = archivo.read()
        cursor.execute("INSERT INTO hojas (idhoja, idfecha, fecha_emision, nombre, direccion, telefono, servicio, objeto, notas, total, enganche, tipopago, acuerdo_1, interes_1, fecha_1, acuerdo_2, interes_2, fecha_2, acuerdo_3, interes_3, fecha_3, acuerdo_4, interes_4, fecha_4, notapago, empresa, mapa) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)", (datos_data[0], datos_data[1], datos_data[2], datos_data[3].upper().strip(), datos_data[4].upper().strip(), telefono, datos_data[6], datos_data[7].upper().strip(), datos_data[8].upper().strip(), datos_data[9], datos_data[10], datos_data[11], datos_data[12], datos_data[13], datos_data[14], datos_data[15], datos_data[16], datos_data[17], datos_data[18], datos_data[19], datos_data[20], datos_data[21], datos_data[22], datos_data[23], datos_data[24].strip().upper(), datos_data[25].strip().upper(), contenido))
    #cursor.execute(f"INSERT INTO hojas (idhoja, idfecha, fecha_emision, nombre, direccion, telefono, servicio, objeto, notas, total, enganche, tipopago, acuerdo_1, interes_1, fecha_1, acuerdo_2, interes_2, fecha_2, acuerdo_3, interes_3, fecha_3, acuerdo_4, interes_4, fecha_4, notapago, empresa, mapa) VALUES ({datos_data[0]}, '{datos_data[1]}', '{datos_data[2]}', '{datos_data[3].upper().strip()}', '{datos_data[4].upper().strip()}', '{telefono}', '{datos_data[6]}', '{datos_data[7].upper().strip()}', '{datos_data[8].upper().strip()}', {datos_data[9]}, {datos_data[10]}, '{datos_data[11]}', {datos_data[12]}, {datos_data[13]}, '{datos_data[14]}', {datos_data[15]}, {datos_data[16]}, '{datos_data[17]}', {datos_data[18]}, {datos_data[19]}, '{datos_data[20]}', {datos_data[21]}, {datos_data[22]}, '{datos_data[23]}', '{datos_data[24].strip().upper()}', '{datos_data[25].strip().upper()}', {datos_data[26]}, '{contenido}')")
    cursor.execute("UPDATE hojas SET fecha_1 = null, acuerdo_1 = null, interes_1 = null, fecha_2 = null, acuerdo_2 = null, interes_2 = null, fecha_3 = null, acuerdo_3 = null, interes_3 = null, fecha_4 = null, acuerdo_4 = null, interes_4 = null where tipopago = 'totalidad' or tipopago = '';")
    for f in range (1,5):
        cursor.execute(f"UPDATE hojas SET fecha_{f} = null, acuerdo_{f} = null, interes_{f} = null where fecha_{f} = '0000-00-00' or fecha_{f} is null;")
    for row in tabla_data:
            if row != [] and row != ['', '']:
                cursor.execute(f"INSERT INTO hojas (idhoja, idfecha, cantidad, material) VALUES ({datos_data[0]}, '{datos_data[1]}', {row[0]}, '{row[1].upper().strip()}')")
    if datos_data[11] == 'totalidad': #and accion_data != 'actualizar':
        cursor.execute(f"INSERT INTO pagos (empresa, motivo, idhoja, cliente, telefono, fecha_vencimiento, fecha_pago, forma_pago, pago, agente) VALUES ('{datos_data[25].strip().upper()}', 'ABONÓ TODO', {datos_data[0]}, '{datos_data[3].upper(). strip()}', '{telefono}', '{datos_data[2]}', '{datos_data[2]}', '{datos_data[26].upper().strip()}', {datos_data[9]}, '{current_user.fullname}');")
        cursor.execute(f"UPDATE hojas SET total = 0 WHERE idhoja = '{datos_data[0]}' and idfecha = '{datos_data[1]}' and cantidad is not null")
        registrar_movimiento(cursor, f'{movimiento.capitalize()} hoja de inspección que abonó en su totalidad. Dicho pago fue registrado en la sección ´Pagos´.', datonuevo=f'N°{datos_data[0]}')
    registrar_movimiento(cursor, f'{movimiento.capitalize()} hoja de inspección.', datonuevo=f'N°{datos_data[0]}')
    db.connection.commit()
    cursor.close()
    return redirect(url_for('registros'))

@app.route('/impulsos')
@login_required
def impulsos():
    cursor = db.connection.cursor()
    cursor.execute("SELECT * from impulsos order by fecha_registro")
    impulsos = cursor.fetchall()
    cursor.execute("select empresa from clientes order by empresa")
    empresas = cursor.fetchall()
    cursor.close()
    return render_template('impulsos.html', impulsos=impulsos, empresas=empresas)

@app.route('/set-timer', methods=['POST'])
@login_required
def set_timer():
    data = request.get_json()
    minutos=data.get('minutes')    
    segundos=data.get('seconds')    
    iduser=data.get('idUser')
    cursor = db.connection.cursor()
    cursor.execute("USE administracion_los_andes")
    cursor.execute("INSERT INTO timer (minutos, segundos, id_usuario) VALUES (%s, %s, %s)",(minutos, segundos, iduser))
    db.connection.commit()
    cursor.close()

    return jsonify({'response': 'exitoso', 'min':minutos,'seg':segundos, 'idu':iduser})

@app.route('/get-timer', methods=['POST'])
@login_required
def get_timer():
    try:
        payload = request.get_json(force=True) or {}
        user_id = payload.get('id')
        qtype   = payload.get('type')

        if not user_id:
            return jsonify({'error': 'Falta id de usuario'}), 400

        cursor = db.connection.cursor()

        if qtype == 'personalizado':
            start = payload.get('start')  
            end   = payload.get('end')    
            if not start or not end:
                cursor.close()
                return jsonify({'error': 'Faltan start o end'}), 400

            sql = """
                SELECT minutos, segundos, created_at
                FROM gestion_equipo_legal.timer
                WHERE id_usuario = %s
                  AND created_at >= %s
                  AND created_at <  DATE_ADD(%s, INTERVAL 1 DAY)
            """

            cursor.execute(sql, (user_id, f"{start} 00:00:00", f"{end} 00:00:00"))
            rows = cursor.fetchall()
            cursor.close()
            return jsonify({'response': rows})

    
        elif qtype == 'dia':
            day = payload.get('day') 
            if not day:
                cursor.close()
                return jsonify({'error': 'Falta day'}), 400

            sql = """
                SELECT minutos, segundos, created_at
                FROM gestion_equipo_legal.timer
                WHERE id_usuario = %s
                  AND created_at >= %s
                  AND created_at <  DATE_ADD(%s, INTERVAL 1 DAY)
            """
            cursor.execute(sql, (user_id, f"{day} 00:00:00", f"{day} 00:00:00"))
            rows = cursor.fetchall()
            cursor.close()
            return jsonify({'response': rows})
        else:
            sql = """
                SELECT minutos, segundos, created_at
                FROM gestion_equipo_legal.timer
                WHERE id_usuario = %s
                  AND created_at >= DATE_FORMAT(CURDATE(), '%%Y-%%m-01')
                  AND created_at <  DATE_ADD(DATE_FORMAT(CURDATE(), '%%Y-%%m-01'), INTERVAL 1 MONTH)
            """
            cursor.execute(sql, (user_id,))
            rows = cursor.fetchall()
            cursor.close()
            return jsonify({'response': rows})

    except Exception as e:
        try:
            cursor.close()
        except Exception:
            pass
        return jsonify({'error': 'Error interno', 'detail': str(e)}), 500

def pagina_no_encontrada(error):
    return render_template('error404.html'), 404

def pagina_no_autorizada(error):
    return render_template('error401.html'), 401

app.register_error_handler(401, pagina_no_autorizada)
app.register_error_handler(404, pagina_no_encontrada)

if __name__ == '__main__':
    app.run(debug=app.config.get('DEBUG', False), port=int(os.environ.get('PORT', 5001)))
    #
    #app.config.from_object(config['development'])
    #app.register_error_handler(401, pagina_no_autorizada)
    #app.register_error_handler(404, pagina_no_encontrada)
    #app.run(debug=False)
    #app.run(debug=False, port=30358, host='admin.losandestx.com')
    #app.run(host='0.0.0.0', port=80, debug=True)

