import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, matplotlib.dates as md
from datetime import date, timedelta as td
C={'S1':'#16734F','S2':'#2E8B6A','S3':'#5B4B8A','S4':'#F29F3D','P':'#3F6E9A','X':'#7A7A7A'}
rows=[('Sprint 1 · MVP',None),
('HU-1 Registro del prestador','S1','2026-10-01','2026-10-14',None),
('HU-2 Certificaciones','S1','2026-10-01','2026-10-14','2026-10-18'),
('HU-3 Búsqueda por rubro y cobertura','S1','2026-10-01','2026-10-14',None),
('HU-4 Solicitud y aceptación','S1','2026-10-01','2026-10-14',None),
('Sprint 2 · Cuentas y verificación',None),
('HU-5 Cuentas y roles','S2','2026-10-15','2026-10-28',None),
('HU-6 Disponibilidad','S2','2026-10-15','2026-10-28',None),
('HU-7 Mapa de prestadores','S2','2026-10-15','2026-10-28','2026-11-04'),
('HU-8 Notificaciones push','S2','2026-10-15','2026-10-28','2026-11-30'),
('HU-9 Revisión por el administrador','S2','2026-10-15','2026-10-28',None),
('Sprint 3 · Identidad del prestador',None),
('HU-19 Escaneo del DNI','S3','2026-10-29','2026-11-11',None),
('HU-20 Reconocimiento facial','S3','2026-10-29','2026-11-11','2026-11-26'),
('HU-21 Consentimiento biométrico','S3','2026-10-29','2026-11-11',None),
('HU-13 Suspensión y bloqueo','S3','2026-10-29','2026-11-11','2026-11-26'),
('Sprint 4 · IA y seguimiento',None),
('HU-10 Recomendación con IA','S4','2026-11-12','2026-11-25',None),
('HU-11 Seguimiento del servicio','S4','2026-11-12','2026-11-25',None),
('HU-12 Calificación del servicio','S4','2026-11-12','2026-11-25',None),
('Plataformas y cierre',None),
('App Android (Kotlin + Compose)','P','2026-11-14','2026-11-30',None),
('Back End Spring Boot','P','2026-11-17','2026-11-28',None),
('Chat, validación E2E y MVVM','P','2026-11-28','2026-11-30',None),
('Manual, prueba de estrés, web móvil','P','2026-11-30','2026-12-02',None),
('Documentación de entrega','P','2026-12-02','2026-12-03',None),
]
D=lambda s: md.date2num(date.fromisoformat(s))
fig,ax=plt.subplots(figsize=(15,9.2),dpi=170)
y=0; labels=[]
for r in rows:
    if r[1] is None:
        ax.text(D('2026-09-30')-0.3,y,r[0],ha='right',va='center',fontsize=10.5,fontweight='bold',color='#1B2B24')
        y+=1; continue
    n,k,a,b,ext=r
    ax.barh(y,D(b)-D(a)+1,left=D(a),height=0.62,color=C[k],edgecolor='none')
    if ext:
        ax.barh(y,D(ext)-D(b),left=D(b)+1,height=0.62,color=C[k],alpha=0.35,hatch='////',edgecolor='white',linewidth=0)
    ax.text(D('2026-09-30')-0.3,y,n,ha='right',va='center',fontsize=9.5,color='#333')
    y+=1
for s,l in [('2026-10-01','Sprint 1'),('2026-10-15','Sprint 2'),('2026-10-29','Sprint 3'),('2026-11-12','Sprint 4'),('2026-11-26','Cierre')]:
    ax.axvline(D(s),color='#C9D6CF',lw=1,zorder=0); ax.text(D(s)+0.3,-1.1,l,fontsize=9,color='#3F5A4E',fontweight='bold')
ax.axvline(D('2026-12-03'),color='#C0392B',lw=1.6); ax.text(D('2026-12-03')-0.3,-1.1,'Expo 03/12',color='#C0392B',fontsize=9,ha='right',fontweight='bold')
ax.set_ylim(y-0.4,-1.6); ax.set_yticks([]); ax.set_xlim(D('2026-09-30'),D('2026-12-06'))
ax.xaxis.set_major_locator(md.WeekdayLocator(byweekday=md.TH)); ax.xaxis.set_major_formatter(md.DateFormatter('%d/%m'))
ax.tick_params(axis='x',labelsize=9,colors='#555'); ax.grid(axis='x',color='#EEE',zorder=0)
for s in ['top','right','left']: ax.spines[s].set_visible(False)
from matplotlib.patches import Patch
ax.legend(handles=[Patch(color=C['S1'],label='Trabajo dentro del sprint'),Patch(facecolor=C['S2'],alpha=0.35,hatch='////',label='Arrastre hasta unirse a main'),Patch(color=C['P'],label='Plataformas y cierre')],loc='lower left',fontsize=9,frameon=False,ncol=3,bbox_to_anchor=(0,-0.09))
ax.set_title('ChambaPE · Diagrama de Gantt (01/10 – 03/12/2026)',fontsize=14,fontweight='bold',color='#1B2B24',pad=22,loc='left')
plt.subplots_adjust(left=0.24,right=0.97,top=0.92,bottom=0.09)
for e in ['png']: plt.savefig('gantt.'+e)
