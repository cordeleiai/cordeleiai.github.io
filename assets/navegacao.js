// Navegação da Cordel Ei-Ai: menu fixo ao rolar, voltar ao topo e voltar ao texto das citações [n].
(function () {
  var reduzir = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var jeito = reduzir ? 'auto' : 'smooth';
  var barra = document.querySelector('.barra-fixa');
  var botao = document.querySelector('.topo-botao');
  var capa = document.querySelector('[data-capa]') || document.querySelector('.capa');

  // altura do que fica preso no alto (menu fixo da página inicial ou barra do folheto), para os saltos pararem
  // logo abaixo dela (scroll-padding-top em navegacao.css)
  function medirBarra() {
    var web = document.querySelector('.barra-web'), h = 0;
    if (barra) h = barra.offsetHeight;
    else if (web) { var pos = getComputedStyle(web).position; if (pos === 'sticky' || pos === 'fixed') h = web.offsetHeight; }
    document.documentElement.style.setProperty('--barra-altura', h + 'px');
  }
  medirBarra();
  window.addEventListener('resize', medirBarra);

  // menu fixo e botão aparecem quando a capa sai da tela
  function mostrar(visivel) {
    if (barra) barra.classList.toggle('visivel', visivel);
    if (botao) botao.classList.toggle('oculto', !visivel);
  }
  if (capa && 'IntersectionObserver' in window) {
    new IntersectionObserver(function (es) { mostrar(!es[0].isIntersecting); }).observe(capa);
  } else {
    var conferir = function () { mostrar(window.pageYOffset > window.innerHeight * 0.6); };
    window.addEventListener('scroll', conferir, { passive: true });
    conferir();
  }

  // voltar ao topo, com o foco de volta ao começo da página para quem usa teclado
  if (botao) {
    botao.addEventListener('click', function (ev) {
      ev.preventDefault();
      window.scrollTo({ top: 0, behavior: jeito });
      var inicio = document.getElementById('topo') || document.body;
      if (!inicio.hasAttribute('tabindex')) inicio.setAttribute('tabindex', '-1');
      try { inicio.focus({ preventScroll: true }); } catch (e) { /* navegador antigo */ }
      if (history.replaceState) history.replaceState(null, '', location.pathname + location.search);
    });
  }

  // no menu fixo, sublinha a seção que está na tela
  if (barra && 'IntersectionObserver' in window) {
    var links = Array.prototype.slice.call(barra.querySelectorAll('.links a[href^="#"]'));
    var porId = {};
    links.forEach(function (a) { porId[a.getAttribute('href').slice(1)] = a; });
    var vigia = new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        if (!e.isIntersecting) return;
        links.forEach(function (a) { a.removeAttribute('aria-current'); });
        var a = porId[e.target.id];
        if (a) {
          a.setAttribute('aria-current', 'true');
          if (a.scrollIntoView && barra.classList.contains('visivel')) {
            var caixa = a.parentNode;
            var x = caixa.scrollLeft + a.getBoundingClientRect().left - caixa.getBoundingClientRect().left
                    - caixa.clientWidth / 2 + a.offsetWidth / 2;
            caixa.scrollTo ? caixa.scrollTo({ left: x, behavior: jeito }) : (caixa.scrollLeft = x);
          }
        }
      });
    }, { rootMargin: '-45% 0px -50% 0px' });
    Object.keys(porId).forEach(function (id) { var s = document.getElementById(id); if (s) vigia.observe(s); });
  }

  // voltar ao texto: cada referência ganha um link que devolve o leitor à citação [n] de onde ele saiu
  var citacoes = Array.prototype.slice.call(document.querySelectorAll('a[href^="#ref-"]'));
  var ultima = {};
  citacoes.forEach(function (a) {
    a.addEventListener('click', function () { ultima[a.getAttribute('href').slice(1)] = a; });
  });
  Array.prototype.forEach.call(document.querySelectorAll('li[id^="ref-"]'), function (li) {
    var primeira = null;
    for (var i = 0; i < citacoes.length; i++) {
      if (citacoes[i].getAttribute('href') === '#' + li.id && !li.contains(citacoes[i])) { primeira = citacoes[i]; break; }
    }
    if (!primeira || li.querySelector('.voltar-texto')) return;
    var volta = document.createElement('a');
    volta.href = '#';
    volta.className = 'voltar-texto';
    volta.textContent = '↑ voltar ao texto';
    volta.setAttribute('aria-label', 'Voltar ao ponto do texto que cita a referência ' + li.id.replace('ref-', ''));
    volta.addEventListener('click', function (ev) {
      ev.preventDefault();
      var alvo = ultima[li.id] || primeira;
      alvo.scrollIntoView({ behavior: jeito, block: 'center' });
      alvo.classList.add('cit-alvo');
      setTimeout(function () { alvo.classList.remove('cit-alvo'); }, 1800);
      try { alvo.focus({ preventScroll: true }); } catch (e) { /* navegador antigo */ }
    });
    (li.lastElementChild || li).appendChild(volta);
  });
})();
