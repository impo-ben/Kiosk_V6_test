import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from datetime import date, timedelta, datetime
from pathlib import Path
import random, subprocess, os, threading, queue

root=tk.Tk(); root.title('GitHub Sandbox Commit Generator'); root.geometry('850x650')
fields={}; events=queue.Queue(); busy=False; plan=[]
frame=ttk.Frame(root,padding=18); frame.pack(fill='both',expand=True)
for label,value in [('Start date','2026-01-01'),('End date','2026-11-30'),('Total commits','500'),('GitHub email',''),('New repository folder',''),('GitHub remote URL','')]:
    row=ttk.Frame(frame); row.pack(fill='x',pady=4)
    ttk.Label(row,text=label,width=24).pack(side='left'); v=tk.StringVar(value=value); fields[label]=v
    ttk.Entry(row,textvariable=v).pack(side='left',fill='x',expand=True)
    if label=='New repository folder':
        ttk.Button(row,text='Browse',command=lambda: fields['New repository folder'].set(filedialog.askdirectory())).pack(side='right')
canvas=tk.Canvas(frame,height=135,background='#ffffff',highlightthickness=0); canvas.pack(fill='x',pady=12)
status=tk.StringVar(value='Generate a preview first.'); ttk.Label(frame,textvariable=status).pack(anchor='w')
log=tk.Text(frame,height=12,state='disabled'); log.pack(fill='both',expand=True,pady=8)
def preview():
    global plan
    try:
        a=date.fromisoformat(fields['Start date'].get()); b=date.fromisoformat(fields['End date'].get()); n=int(fields['Total commits'].get()); days=(b-a).days+1
        if not 1<=days<=366 or not 1<=n<=5000 or b>date.today(): raise ValueError('Use 1–366 past/current days and 1–5000 commits.')
        weights=[random.random()*(0.3 if (a+timedelta(days=i)).weekday()>=5 else 1) if random.random()>0.25 else 0 for i in range(days)]
        if not sum(weights): weights[0]=1
        plan=sorted(random.choices(range(days),weights=weights,k=n)); plan=[a+timedelta(days=i) for i in plan]
        from collections import Counter
        c=Counter(plan); canvas.delete('all'); colors=['#ebedf0','#9be9a8','#40c463','#30a14e','#216e39']
        for i in range(days):
            x=12+(i//7)*14; y=12+(i%7)*14; canvas.create_rectangle(x,y,x+11,y+11,fill=colors[min(4,c[a+timedelta(days=i)])],outline='')
        status.set(f'{n} synthetic commits across {len(c)} active days. Preview only.')
    except Exception as e: plan=[]; messagebox.showerror('Invalid settings',str(e))
def run_git(folder,args,env=None):
    p=subprocess.run(['git',*args],cwd=folder,env=env,text=True,capture_output=True,timeout=120)
    if p.returncode: raise RuntimeError(p.stderr or p.stdout)
    return p.stdout

def generate():
    global busy
    if busy:return
    if not plan: messagebox.showerror('Preview required','Generate a preview first.'); return
    folder=fields['New repository folder'].get().strip(); email=fields['GitHub email'].get().strip(); remote=fields['GitHub remote URL'].get().strip()
    if not folder or '@' not in email: messagebox.showerror('Missing settings','Enter a new folder and GitHub email.'); return
    p=Path(folder).resolve()
    if p.exists() and (not p.is_dir() or any(p.iterdir())): messagebox.showerror('Safety check','Choose an empty or nonexistent folder.'); return
    if remote and not (remote.startswith('https://github.com/') or remote.startswith('git@github.com:')): messagebox.showerror('Remote','Use a GitHub HTTPS or SSH repository URL.'); return
    if not messagebox.askyesno('Confirm',f'Create {len(plan)} synthetic test commits in {p}? The README will disclose the synthetic history.'):return
    busy=True; dates=plan.copy()
    def worker():
        try:
            p.mkdir(parents=True,exist_ok=True)
            if any(p.iterdir()): raise RuntimeError('Folder is no longer empty.')
            run_git(p,['init','-b','main']); run_git(p,['config','user.name','Sandbox Test Generator']); run_git(p,['config','user.email',email]); run_git(p,['config','commit.gpgsign','false'])
            (p/'README.md').write_text('# Synthetic Git history sandbox\n\nAll commits in this repository are generated test data with randomized historical timestamps. They do not represent actual development activity.\n',encoding='utf-8')
            for i,d in enumerate(dates,1):
                stamp=f'{d.isoformat()}T12:{random.randrange(60):02d}:{random.randrange(60):02d}+00:00'; env=os.environ.copy(); env.update(GIT_AUTHOR_DATE=stamp,GIT_COMMITTER_DATE=stamp)
                (p/'synthetic-events.txt').open('a',encoding='utf-8').write(f'{i}: synthetic test event {stamp}\n')
                run_git(p,['add','README.md','synthetic-events.txt']); run_git(p,['commit','-m',f'Synthetic test event {i}'],env)
                if i%10==0 or i==len(dates): events.put(('log',f'Created {i}/{len(dates)} commits'))
            if remote: run_git(p,['remote','add','origin',remote])
            events.put(('done','Local history created. Use Push to publish to your empty sandbox repository.'))
        except Exception as e: events.put(('done',f'Error: {e}'))
    threading.Thread(target=worker,daemon=True).start()
def push():
    global busy
    if busy:return
    p=Path(fields['New repository folder'].get()).resolve()
    try:
        if not (p/'README.md').read_text(encoding='utf-8').startswith('# Synthetic Git history sandbox'): raise ValueError('Not a sandbox repository.')
        remote=run_git(p,['remote','get-url','origin']).strip()
    except Exception as e: messagebox.showerror('Push',str(e));return
    if not messagebox.askyesno('Publish synthetic history',f'Push labelled test history to {remote}?'):return
    busy=True
    def worker():
        try: events.put(('done',run_git(p,['push','-u','origin','main']) or 'Push completed.'))
        except Exception as e: events.put(('done',f'Push failed: {e}'))
    threading.Thread(target=worker,daemon=True).start()
def poll():
    global busy
    while not events.empty():
        kind,msg=events.get(); log.configure(state='normal'); log.insert('end',msg+'\n'); log.see('end'); log.configure(state='disabled'); status.set(msg)
        if kind=='done':busy=False
    root.after(150,poll)
buttons=ttk.Frame(frame); buttons.pack(fill='x')
for name,fn in [('Randomize preview',preview),('Generate local commits',generate),('Push to GitHub',push)]: ttk.Button(buttons,text=name,command=fn).pack(side='left',padx=5)
root.after(150,poll); root.mainloop()
