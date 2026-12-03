(function(){
  var q=new URLSearchParams(location.search).get('q');
  if(!q)return;
  q=q.trim().toLowerCase().slice(0,100);
  var input=document.querySelector('.shelf-search input[name=q]');
  if(input)input.value=q;
  fetch('/search.json').then(function(r){return r.json()}).then(function(all){
    var words=q.split(/\s+/).filter(Boolean);
    var hits=all.filter(function(s){var t=(s.t+' '+s.c+' '+s.s).toLowerCase();return words.every(function(w){return t.indexOf(w)>-1})});
    var grid=document.querySelector('#stories .grid');
    if(!grid)return;
    var pag=document.querySelector('.pagination');if(pag)pag.hidden=true;
    var cards=[].slice.call(grid.querySelectorAll('.card'));
    var urls=hits.map(function(h){return h.u});
    var shown=0;
    cards.forEach(function(c){var a=c.querySelector('h3 a');var ok=a&&urls.indexOf(a.getAttribute('href'))>-1;c.hidden=!ok;if(ok)shown++});
    if(!shown){var p=document.createElement('p');p.textContent='No stories matched “'+q+'”. Try a different word.';grid.parentNode.insertBefore(p,grid)}
  });
})();
