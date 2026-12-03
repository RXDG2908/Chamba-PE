import subprocess
V='#16734F'; N='#F29F3D'
ents={
 'usuario':('auth_user (Usuario)',[('PK','id','int'),('','username','varchar'),('','email','varchar'),('','password','varchar')]),
 'perfil':('usuarios_perfil',[('PK','id','int'),('FK','usuario_id','int'),('','rol','cliente / prestador / admin'),('','firebase_uid','varchar'),('','telefono','varchar'),('','foto','imagen')]),
 'prestador':('prestadores_prestador',[('PK','id','int'),('FK','usuario_id','int'),('','dni','char(8)'),('','nombres, apellidos','varchar'),('','latitud, longitud','decimal'),('','radio_cobertura_km','int'),('','disponible','bool'),('','estado','pendiente / verificado'),('','calificacion_promedio','decimal'),('','calificaciones_total','int')]),
 'rubro':('prestadores_rubro',[('PK','id','int'),('','nombre','varchar')]),
 'pr':('prestador_rubros (N:M)',[('FK','prestador_id','int'),('FK','rubro_id','int')]),
 'cert':('certificaciones',[('PK','id','int'),('FK','prestador_id','int'),('','archivo','PDF/JPG ≤ 5 MB'),('','estado','varchar')]),
 'rev':('revision_documento',[('PK','id','int'),('FK','documento_id','int'),('FK','revisor_id','int'),('','estado','varchar'),('','comentario','text')]),
 'sancion':('sancion_cuenta',[('PK','id','int'),('FK','usuario_id','int'),('','tipo','suspensión / bloqueo'),('','motivo','text'),('','hasta','datetime')]),
 'sol':('servicios_solicitud',[('PK','id','int'),('FK','prestador_id','int'),('FK','cliente_id','int'),('FK','rubro_id','int'),('','descripcion','varchar(500)'),('','latitud, longitud','decimal'),('','estado','pendiente → finalizada'),('','creada, respondida','datetime')]),
 'cambio':('cambio_estado',[('PK','id','int'),('FK','solicitud_id','int'),('','estado','varchar(20)'),('','fecha','datetime')]),
 'msg':('mensaje (chat)',[('PK','id','int'),('FK','solicitud_id','int'),('FK','autor_id','int'),('','texto','varchar(500)'),('','leido','bool')]),
 'cal':('calificacion',[('PK','id','int'),('FK','solicitud_id','int (única)'),('FK','prestador_id','int'),('FK','cliente_id','int'),('','estrellas','1 a 5'),('','comentario','varchar(500)')]),
 'fcm':('token_fcm',[('PK','id','int'),('FK','usuario_id','int'),('','token','varchar')]),
 'cons':('consentimiento',[('PK','id','int'),('FK','usuario_id','int'),('','finalidad','varchar'),('','version_texto','varchar'),('','revocado_en','datetime')]),
 'dni':('intento_dni',[('PK','id','int'),('FK','prestador_id','int'),('','resultado','varchar'),('','dni_leido','char(8)'),('','mrz_valida','bool')]),
 'facial':('intento_facial',[('PK','id','int'),('FK','prestador_id','int'),('FK','intento_dni_id','int'),('','parpadeo','bool'),('','similitud','float'),('','decision','varchar')]),
 'elim':('solicitud_eliminacion_dni',[('PK','id','uuid'),('FK','prestador_id','int'),('','estado','varchar')]),
 'evento':('evento_eliminacion_dni',[('PK','id','int'),('FK','solicitud_id','uuid'),('','estado','varchar'),('','fecha','datetime')]),
}
grupos=[('Cuentas y administración','#EEF4FB',['usuario','perfil','sancion','fcm','rev']),
 ('Prestadores','#E8F3EE',['prestador','rubro','pr','cert']),
 ('Servicios (solicitud, seguimiento, chat, calificación)','#FDF3E6',['sol','cambio','msg','cal']),
 ('Verificación de identidad (DNI, rostro, consentimiento)','#F3EEF8',['cons','dni','facial','elim','evento'])]
def node(k):
    t,rows=ents[k]
    r=''.join(f'<TR><TD ALIGN="LEFT"><FONT COLOR="{N if a=="PK" else "#555555"}"><B>{a or " "}</B></FONT></TD><TD ALIGN="LEFT">{c}</TD><TD ALIGN="LEFT"><FONT COLOR="#6B6B6B">{ty}</FONT></TD></TR>' for a,c,ty in rows)
    return f'{k} [label=<<TABLE BORDER="1" COLOR="{V}" CELLBORDER="0" CELLSPACING="0" CELLPADDING="4" BGCOLOR="white"><TR><TD COLSPAN="3" BGCOLOR="{V}"><FONT COLOR="white"><B>{t}</B></FONT></TD></TR>{r}</TABLE>>];'
# (a,b,card_a,card_b,label)  1 = tee, n = crow, 0..1 = odot tee
rels=[('usuario','perfil','1','1','tiene'),('usuario','prestador','1','01','es'),('prestador','pr','1','n',''),('rubro','pr','1','n',''),
('prestador','cert','1','n','sube'),('cert','rev','1','01','se revisa'),('usuario','rev','1','n','revisa'),('usuario','sancion','1','n','recibe'),
('usuario','fcm','1','n','registra'),('usuario','sol','01','n','envía'),('prestador','sol','1','n','recibe'),('rubro','sol','1','n',''),
('sol','cambio','1','n','historial'),('sol','msg','1','n','chat'),('usuario','msg','1','n','escribe'),('sol','cal','1','01','se califica'),
('prestador','cal','1','n','obtiene'),('usuario','cons','1','n','acepta'),('prestador','dni','1','n','escanea'),('prestador','facial','1','n','selfie'),
('dni','facial','01','n','compara'),('prestador','elim','1','n','pide borrar'),('elim','evento','1','n','registra')]
ah={'1':'teetee','01':'teeodot','n':'crowodot'}
out=['digraph MER { graph [rankdir=TB, splines=true, nodesep=0.3, ranksep=0.7, newrank=true, fontname="Arial", pad=0.3, bgcolor="white", label=<<B>ChambaPE · Modelo Entidad-Relación</B><BR/><FONT POINT-SIZE="11">Tablas de la base compartida (Django crea las tablas con sus migraciones; Spring Boot las usa con JPA)</FONT>>, labelloc=t, fontsize=18];',
 'node [shape=plaintext, fontname="Arial", fontsize=11]; edge [fontname="Arial", fontsize=10, color="#3F5A4E", fontcolor="#3F5A4E", dir=both];']
for i,(g,c,ks) in enumerate(grupos):
    out.append(f'subgraph cluster_{i} {{ label=<<B>{g}</B>>; style="rounded,filled"; fillcolor="{c}"; color="#C9D6CF"; fontsize=13;')
    out+= [node(k) for k in ks]; out.append('}')
for a,b,ca,cb,l in rels:
    out.append(f'{a} -> {b} [arrowtail={ah[ca]}, arrowhead={ah[cb]}, label="{l}"];')
out.append('}')
open('mer.dot','w').write('\n'.join(out))
d=''
subprocess.run(['dot','-Tpng','-Gdpi=170','mer.dot','-o',d+'mer.png'],check=True)
subprocess.run(['dot','-Tsvg','mer.dot','-o',d+'mer.svg'],check=True)
