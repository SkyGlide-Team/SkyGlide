'use strict';
(() => {
  const KEY = 'skyglide.practice.v1';
  const PARENTS = [{ id: 'bar', key: 'bookmark_bar', title: 'Bookmarks bar' }, { id: 'other', key: 'other', title: 'Other bookmarks' }];
  const seed = () => ({ next: 2, folders: [{ id: 'f1', title: 'Archive', parentId: 'bar' }] });
  const $ = (id) => document.getElementById(id);
  const read = () => { try { return JSON.parse(localStorage.getItem(KEY)) || seed(); } catch { return seed(); } };

  let state = read();
  let selected = 'bar';

  const view = (s) => ({
    parents: PARENTS,
    folders: s.folders.map((f) => {
      const p = PARENTS.find((x) => x.id === f.parentId);
      return { ...f, parentTitle: p.title, parentKey: p.key };
    })
  });
  function render() {
    $('tree').replaceChildren(...PARENTS.map((p) => {
      const d = document.createElement('div');
      d.setAttribute('role', 'treeitem');
      d.setAttribute('aria-label', p.title);
      d.setAttribute('aria-selected', String(p.id === selected));
      d.textContent = p.title;
      d.onclick = () => { selected = p.id; render(); };
      return d;
    }));
    $('list').replaceChildren(...state.folders.filter((f) => f.parentId === selected).map((f) => {
      const li = document.createElement('li');
      li.textContent = f.title; li.dir = 'auto';
      return li;
    }));
  }
  function add(title) {
    if (!title) return false;
    state.folders.push({ id: `f${state.next++}`, title, parentId: selected });
    localStorage.setItem(KEY, JSON.stringify(state));
    render();
    return true;
  }

  $('organize').onclick = () => { $('menu').hidden = !$('menu').hidden; };
  $('addFolder').onclick = () => { $('menu').hidden = true; $('name').value = ''; $('dialog').showModal(); $('name').focus(); };
  $('sort').onclick = () => { $('menu').hidden = true; state.folders.sort((a, b) => a.title.localeCompare(b.title)); render(); };
  $('cancel').onclick = () => $('dialog').close();
  $('save').onclick = () => { if (add($('name').value)) $('dialog').close(); };
  $('name').onkeydown = (e) => { if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); $('save').onclick(); } };

  $('quick').onclick = () => { $('inline').hidden = false; $('inlineName').value = ''; $('inlineName').focus(); };
  const create = () => { if (add($('inlineName').value)) $('inline').hidden = true; };
  $('create').onclick = create;
  $('inlineName').onkeydown = (e) => { if (e.key === 'Enter' && !e.isComposing) create(); };

  window.board = {
    state: () => view(state),
    stored: () => view(read()),
    select(id) { selected = id; render(); return true; },
    reset() { state = seed(); localStorage.setItem(KEY, JSON.stringify(state)); selected = 'bar'; render(); return true; }
  };
  render();
})();
