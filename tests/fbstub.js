// 시험용 가짜 파이어베이스: 페이지를 새로 열어도 같은 탭 안에서는 자료가 남도록 sessionStorage에 보관
// 문서 경로("jjim/abc", "jjim/abc/gear/g-1")를 그대로 열쇠로 써서 하위 칸·질의·트랜잭션·익명 로그인까지 흉내 냄
(function(){
  let docs={}; try{ docs=JSON.parse(sessionStorage.getItem('__fbdocs')||'{}'); }catch(e){}
  const persist=()=>{ try{ sessionStorage.setItem('__fbdocs', JSON.stringify(docs)); }catch(e){} };
  const docSubs={}, qSubs=[];
  let user=null; const authCbs=[];
  const notifyAuth=()=>authCbs.forEach(cb=>setTimeout(()=>cb(user),0));
  const authObj={
    get currentUser(){return user;},
    onAuthStateChanged(cb){authCbs.push(cb); setTimeout(()=>cb(user),0); return ()=>{};},
    signInWithPopup(){ user=Object.assign({isAnonymous:false}, window.__fakeUser); notifyAuth(); return Promise.resolve({user}); },
    signInWithRedirect(){ return this.signInWithPopup(); },
    signInAnonymously(){ user={uid:'anon-'+Math.random().toString(36).slice(2,8), isAnonymous:true}; notifyAuth(); return Promise.resolve({user}); },
    getRedirectResult(){ return Promise.resolve(null); },
    signOut(){ user=null; notifyAuth(); return Promise.resolve(); }
  };
  const clone=v=>JSON.parse(JSON.stringify(v));
  function snap(path){ const d=docs[path]; return {id:path.split('/').pop(), exists:!!d, data:()=>d&&clone(d)}; }
  function parentOf(path){ return path.split('/').slice(0,-1).join('/'); }
  function emit(path){
    (docSubs[path]||[]).forEach(cb=>setTimeout(()=>cb(snap(path)),0));
    const coll=parentOf(path); qSubs.filter(q=>q.q.coll===coll).forEach(q=>setTimeout(()=>q.cb(runQuery(q.q)),0));
  }
  function runQuery(q){
    let list=Object.keys(docs).filter(p=>parentOf(p)===q.coll).map(p=>snap(p));
    for(const [f,op,v] of q.where){ list=list.filter(s=>{ const x=(s.data()||{})[f]; return op==='=='?x===v : op==='in'?v.includes(x) : true; }); }
    if(q.order){ const [f,dir]=q.order; list.sort((a,b)=>{ const x=(a.data()||{})[f]||'', y=(b.data()||{})[f]||''; return (x<y?-1:x>y?1:0)*(dir==='desc'?-1:1); }); }
    if(q.lim) list=list.slice(0,q.lim);
    return {docs:list, empty:!list.length, size:list.length, forEach:f=>list.forEach(f)};
  }
  function query(coll, where, order, lim){
    const q={coll, where:where||[], order, lim};
    return {
      where:(f,op,v)=>query(coll,[...q.where,[f,op,v]],order,lim),
      orderBy:(f,dir)=>query(coll,q.where,[f,dir||'asc'],lim),
      limit:n=>query(coll,q.where,order,n),
      get:()=>Promise.resolve(runQuery(q)),
      onSnapshot:(cb)=>{ const o={q,cb}; qSubs.push(o); setTimeout(()=>cb(runQuery(q)),0); return ()=>{ const i=qSubs.indexOf(o); if(i>=0) qSubs.splice(i,1); }; }
    };
  }
  function docRef(path){
    return {
      path, id:path.split('/').pop(),
      get(){ return Promise.resolve(snap(path)); },
      set(v,opt){ docs[path]= (opt&&opt.merge&&docs[path]) ? Object.assign({}, docs[path], clone(v)) : clone(v); persist(); emit(path); return Promise.resolve(); },
      update(v){ if(!docs[path]) return Promise.reject(new Error('not-found')); docs[path]=Object.assign({}, docs[path], clone(v)); persist(); emit(path); return Promise.resolve(); },
      delete(){ delete docs[path]; persist(); emit(path); return Promise.resolve(); },
      collection(name){ return collRef(path+'/'+name); },
      onSnapshot(cb){ (docSubs[path]=docSubs[path]||[]).push(cb); setTimeout(()=>cb(snap(path)),0); return ()=>{ docSubs[path]=docSubs[path].filter(x=>x!==cb); }; }
    };
  }
  function collRef(coll){
    const q=query(coll);
    return Object.assign({}, q, {
      doc:(id)=>docRef(coll+'/'+(id||('auto'+Math.random().toString(36).slice(2,10)))),
      add:(v)=>{ const r=docRef(coll+'/auto'+Math.random().toString(36).slice(2,10)); return r.set(v).then(()=>r); }
    });
  }
  const db={ collection:c=>collRef(c),
    async runTransaction(fn){ const pend=[]; const tx={get:r=>r.get(), set:(r,v)=>pend.push(()=>r.set(v)), update:(r,v)=>pend.push(()=>r.update(v)), delete:r=>pend.push(()=>r.delete())}; await fn(tx); for(const p of pend) await p(); } };
  const auth=()=>authObj; auth.GoogleAuthProvider=function(){ this.setCustomParameters=()=>{}; };
  window.firebase={ initializeApp(){}, auth, firestore:()=>db };
  window.__fbdocs=docs;
})();
