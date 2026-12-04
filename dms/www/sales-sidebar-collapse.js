/* Collapsible sales sidebar on desktop (≥1200px). Loaded in <head> so the saved
 * state is applied before the first paint. Below 1200px the page's own
 * sidebar-expanded toggle runs unchanged. */
(function(){
  var KEY='dms_sidebar_collapsed';
  var root=document.documentElement;
  var desktop=window.matchMedia('(min-width:1200px)');
  try{ if(localStorage.getItem(KEY)==='1')root.classList.add('sidebar-collapsed'); }catch(e){}

  document.addEventListener('DOMContentLoaded',function(){
    var btn=document.getElementById('sidebar-toggle');
    if(btn){
      btn.setAttribute('aria-expanded',String(!root.classList.contains('sidebar-collapsed')));
      btn.addEventListener('click',function(e){
        if(!desktop.matches)return;
        e.stopImmediatePropagation();
        var collapsed=root.classList.toggle('sidebar-collapsed');
        document.body.classList.remove('sidebar-expanded');
        btn.setAttribute('aria-expanded',String(!collapsed));
        try{ localStorage.setItem(KEY,collapsed?'1':'0'); }catch(err){}
      },true);
    }
    document.querySelectorAll('.sidebar .nav-link').forEach(function(a){
      var s=a.querySelector('span');
      if(s&&!a.title)a.title=s.textContent.trim();
    });
  });
})();
