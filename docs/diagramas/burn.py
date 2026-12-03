import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
S=[('Sprint 1 · 01/10–14/10',30,[30,30,30,23,23,23,23,23,13,13,4],'Cerró con 26 de 30 h; el resto se unió el 18/10'),
('Sprint 2 · 15/10–28/10',30,[30,30,30,30,30,30,30,30,30,30,15],'15 de 23 h comprometidas; HU-8 pasó al Sprint 3'),
('Sprint 3 · 29/10–11/11',24,[24,21,21,21,21,20,17,17,17,17,17],'7 de 24 h al cierre; el resto se unió hasta el 30/11'),
('Sprint 4 · 12/11–25/11',26,[26,26,26,26,26,26,26,26,13,13,0],'26 de 26 h: HU-10, HU-11 y HU-12 completas')]
fig,axs=plt.subplots(2,2,figsize=(12,7.2),dpi=170)
for ax,(t,h,r,n) in zip(axs.flat,S):
    x=list(range(11)); ax.plot(x,[h-h*i/10 for i in x],'--',color='#9AA8A1',lw=1.6,label='Ideal')
    ax.plot(x,r,'-o',color='#16734F',lw=2.2,ms=4,label='Real (horas por unir a main)')
    ax.set_title(t,loc='left',fontsize=12,fontweight='bold',color='#1B2B24'); ax.set_ylim(0,h+3); ax.set_xticks(x)
    ax.set_xlabel('Día hábil',fontsize=9,color='#555'); ax.set_ylabel('Horas pendientes',fontsize=9,color='#555')
    ax.text(0.02,0.04,n,transform=ax.transAxes,fontsize=9,color='#3F5A4E')
    for s in ['top','right']: ax.spines[s].set_visible(False)
    ax.grid(axis='y',color='#EEE'); ax.tick_params(labelsize=8.5,colors='#555')
axs[0,0].legend(fontsize=9,frameon=False,loc='upper right')
plt.tight_layout(); plt.savefig('burndown-sprints.png')
