/* Shelf navigation, paged reading, and locally saved positions. */
(() => {
  "use strict";
  const $ = (selector, root = document) => root.querySelector(selector);
  const bookFiles = window.TianyaCatalog || [];
  const byId = new Map(bookFiles.map(book => [book.id, book]));
  // A reused PDF number alone does not mean two sources are editions of the same title.
  const shelfKey = book => book.edition ? `${book.number}:${book.title}` : book.id;
  const titles = new Map();
  for (const book of bookFiles) {
    const key = shelfKey(book);
    if (!titles.has(key)) titles.set(key, []);
    titles.get(key).push(book);
  }
  const app = $("#app");
  const tools = $("#reader-tools");
  const progressBar = $("#reader-progress");
  const sourceButton = $("#current-source");
  const narrow = matchMedia("(max-width: 760px)");
  const storageKey = "tianya-reader-v1";
  const assetCache = new Map();
  const inFlight = new Map();
  let state, active = null, navigation = 0, scrollFrame = 0;
  let category = "全部", shelfQuery = "", pendingHit = "";
  try { state = JSON.parse(localStorage.getItem(storageKey)) || {}; } catch { state = {}; }
  state.positions ??= {};
  state.font = Math.max(15, Math.min(30, Number(state.font) || 19));
  window.Tianya = {
    chunk: (book, n, blocks) => assetCache.set(`${book}/${n}`, blocks),
    searchIndex: (book, entries) => assetCache.set(`search/${book}`, entries),
  };

  function save() {
    try { localStorage.setItem(storageKey, JSON.stringify(state)); } catch { /* Reader still works. */ }
  }
  function make(tag, className, text) {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (text != null) el.textContent = text;
    return el;
  }
  function link(text, href, className) {
    const el = make("a", className, text);
    el.href = href;
    return el;
  }
  function button(text, className, handler) {
    const el = make("button", className, text);
    el.type = "button";
    el.addEventListener("click", handler);
    return el;
  }
  function canonical(text) {
    return String(text).normalize("NFKC").toLowerCase().replace(/\s+/g, "");
  }
  function positionOf(book) {
    const pos = state.positions[book.id];
    return pos && pos.p >= 1 && pos.p <= book.pages ? pos : null;
  }
  function readerRoute(book, page, anchor) {
    return `#read/${book.id}${page ? `/${page}${anchor ? `/${anchor}` : ""}` : ""}`;
  }
  function openTab(href, label, className) {
    const a = link(label, href, className);
    a.target = "_blank";
    a.rel = "noopener";
    return a;
  }
  function sourceUrl(book, page = book.start) {
    const remote = window.TianyaOriginals?.[book.id];
    // Local originals stay available offline; public hosting must never link outside this site.
    const local = location.protocol === "file:" || ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
    const original = remote || (local ? `../e-book/${encodeURIComponent(book.source)}` : "");
    return original ? `${original}#page=${page}` : "";
  }
  function setSourceLink(anchor, href, label) {
    anchor.hidden = !href;
    if (href) anchor.href = href;
    else anchor.removeAttribute("href");
    if (label) {
      anchor.title = label;
      anchor.setAttribute("aria-label", label);
    }
  }
  function originalLink(book, page, label, className) {
    const anchor = openTab("", label, className);
    setSourceLink(anchor, sourceUrl(book, page), `打开 PDF 第 ${page} 页`);
    return anchor;
  }
  function readChunk(book, index) {
    const key = `${book.id}/${index}`;
    return readAsset(key, `assets/books/${key}.js`);
  }
  function readAsset(key, path) {
    if (assetCache.has(key)) return Promise.resolve(assetCache.get(key));
    if (inFlight.has(key)) return inFlight.get(key);
    if (window.TianyaDeployment?.compressed) {
      const compressedPath = path.endsWith(".js") ? path.replace(/\.js$/, ".json.gz") : path;
      const loading = (async () => {
        if (!("DecompressionStream" in window)) {
          throw new Error("请使用支持正文解压的新版 Chrome、Edge、Firefox 或 Safari。");
        }
        const controller = new AbortController();
        const timer = setTimeout(() => controller.abort(), 60000);
        try {
          const response = await fetch(compressedPath, { signal: controller.signal });
          if (!response.ok) throw new Error(`无法打开书籍资源：${key} (${response.status})`);
          const stream = response.body.pipeThrough(new DecompressionStream("gzip"));
          const value = await new Response(stream).json();
          assetCache.set(key, value);
          return value;
        } finally {
          clearTimeout(timer);
        }
      })().finally(() => inFlight.delete(key));
      inFlight.set(key, loading);
      return loading;
    }
    const loading = new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = path;
      script.onload = () => {
        script.remove();
        if (assetCache.has(key)) resolve(assetCache.get(key));
        else reject(new Error(`书籍资源未注册：${key}`));
      };
      script.onerror = () => {
        script.remove();
        reject(new Error(`无法打开书籍资源：${key}`));
      };
      document.head.append(script);
    }).finally(() => inFlight.delete(key));
    inFlight.set(key, loading);
    return loading;
  }
  function applyPrefs() {
    const dark = state.theme === "dark";
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    document.documentElement.style.setProperty("--script-size", `${state.font}px`);
    $("#theme-tool").textContent = dark ? "浅色" : "深色";
    $("#theme-tool").setAttribute("aria-pressed", String(dark));
    $("#font-value").textContent = `${state.font}px`;
    $('[data-font="-1"]').disabled = state.font <= 15;
    $('[data-font="1"]').disabled = state.font >= 30;
  }
  function updateTheme() {
    state.theme = state.theme === "dark" ? "light" : "dark";
    applyPrefs();
    save();
  }
  function shelf() {
    document.title = "天涯书架";
    tools.hidden = true;
    progressBar.hidden = true;
    const main = make("main", "shelf");
    const intro = make("div", "shelf-intro");
    intro.append(make("p", "eyebrow", "天涯帖子 · 网页阅读"),
      make("h1", "", "天涯书架"),
      make("p", "", `${titles.size} 个书目 · ${bookFiles.length} 份 PDF`));
    main.append(intro);
    const lastBook = byId.get(state.last);
    const last = lastBook && positionOf(lastBook);
    if (last) {
      const resume = make("div", "resume");
      const copy = make("div");
      copy.append(make("strong", "", lastBook.title),
        make("p", "sub", [lastBook.edition, `PDF 第 ${last.p} 页`].filter(Boolean).join(" · ")));
      resume.append(copy, link("继续阅读", readerRoute(lastBook, last.p, last.id), "primary"));
      main.append(resume);
    }
    const filter = make("div", "shelf-filter");
    const field = make("input", "search-field");
    field.type = "search";
    field.value = shelfQuery;
    field.placeholder = "搜书名、作者或编号";
    field.setAttribute("aria-label", field.placeholder);
    const categories = make("div", "categories");
    const count = make("p", "result-count");
    count.setAttribute("role", "status");
    const list = make("ul", "book-list");
    const empty = make("p", "empty", "暂无匹配的书目。");
    function draw() {
      list.replaceChildren();
      const query = canonical(shelfQuery);
      const visible = [...titles.values()].filter(books =>
        (category === "全部" || books[0].category === category) &&
        (!query || books.some(book => canonical(`${book.number} ${book.title} ${book.author} ${book.edition}`).includes(query))));
      for (const versions of visible) {
        const book = versions.find(v => positionOf(v)) || versions[0];
        const li = make("li", "book-row");
        const details = make("div");
        details.append(link(book.title, readerRoute(book), "book-title"));
        const info = [book.author, book.category, versions.length === 1 ? `${book.pages} 页` : ""].filter(Boolean);
        details.append(make("p", "book-meta", info.join(" · ")));
        if (book.edition || versions.length > 1) {
          const badges = make("div", "versions");
          for (const version of versions) {
            badges.append(link(`${version.edition} · ${version.pages} 页`, readerRoute(version), "version"));
          }
          details.append(badges);
        }
        li.append(make("span", "book-number", book.number), details);
        list.append(li);
      }
      empty.hidden = !!visible.length;
      count.textContent = `${visible.length} 个书目`;
      for (const chip of categories.children) chip.setAttribute("aria-pressed", String(chip.textContent === category));
    }
    for (const name of ["全部", ...new Set(bookFiles.map(book => book.category))]) {
      categories.append(button(name, "chip", () => { category = name; draw(); }));
    }
    field.addEventListener("input", () => { shelfQuery = field.value; draw(); });
    filter.append(field, categories);
    main.append(filter, count, list, empty);
    app.replaceChildren(main);
    draw();
    window.scrollTo(0, 0);
  }
  function setPanel(reader, panel, force = false) {
    if (!force && reader.panelMode === panel) panel = "";
    reader.panelMode = panel;
    reader.panel.hidden = !panel;
    reader.shell.classList.toggle("panel-closed", !panel);
    reader.directory.hidden = panel !== "contents";
    reader.find.hidden = panel !== "search";
    for (const el of tools.querySelectorAll("[data-panel]")) {
      el.setAttribute("aria-expanded", String(el.dataset.panel === panel));
    }
    if (panel === "search") $("#find-q", reader.find).focus({ preventScroll: true });
  }
  function directory(reader) {
    const { book } = reader;
    const region = make("div");
    const form = make("form", "jump-form");
    const input = make("input", "page-number");
    input.type = "number";
    input.inputMode = "numeric";
    input.min = 1;
    input.max = book.pages;
    input.required = true;
    input.placeholder = `1–${book.pages}`;
    input.setAttribute("aria-label", "PDF 页码");
    const go = make("button", "tool", "跳页");
    form.append(input, go);
    form.addEventListener("submit", event => {
      event.preventDefault();
      setRoute(readerRoute(book, Number(input.value)));
    });
    region.append(make("h2", "panel-title", "目录"), form);
    const list = make("ol", "directory-list");
    const ranges = Array.from({ length: book.chunkCount }, (_, n) => ({
      title: `第 ${n * 20 + 1}–${Math.min(book.pages, n * 20 + 20)} 页`,
      page: n * 20 + 1, end: Math.min(book.pages, n * 20 + 20),
    }));
    if (book.headings.length) {
      region.append(directoryLinks(reader, book.headings, list));
      const pageGroups = make("details");
      pageGroups.append(make("summary", "directory-link", "按页段浏览"), directoryLinks(reader, ranges));
      region.append(pageGroups);
    } else {
      region.append(directoryLinks(reader, ranges, list));
    }
    return region;
  }
  function directoryLinks(reader, entries, list = make("ol", "directory-list")) {
    for (const entry of entries) {
      const li = make("li");
      const a = link("", readerRoute(reader.book, entry.page, entry.anchor), "directory-link");
      a.dataset.page = entry.page;
      if (entry.end) a.dataset.end = entry.end;
      a.append(make("span", "", entry.title), make("span", "", entry.end ? "" : String(entry.page)));
      li.append(a);
      list.append(li);
    }
    return list;
  }
  function walk(blocks, callback) {
    for (const block of blocks) {
      callback(block);
      if (block.body) walk(block.body, callback);
    }
  }
  function findInBook(reader) {
    const region = make("div");
    const form = make("form", "find-form");
    const field = make("input", "search-field");
    field.id = "find-q";
    field.type = "search";
    field.placeholder = "搜本书正文";
    field.required = true;
    field.setAttribute("aria-label", field.placeholder);
    const submit = make("button", "tool", "搜索");
    const status = make("p", "find-status", "可搜索当前版本的所有正文。");
    status.setAttribute("role", "status");
    const results = make("div");
    form.append(field, submit);
    region.append(make("h2", "panel-title", "书内搜索"), form, status, results);
    let searchId = 0;
    form.addEventListener("submit", async event => {
      event.preventDefault();
      const rawQuery = field.value.trim();
      const query = canonical(rawQuery);
      const id = ++searchId;
      const current = () => active === reader && searchId === id;
      results.replaceChildren();
      if (!query) return;
      status.textContent = "正在查找…";
      const book = reader.book;
      const max = 100;
      let hits = 0;
      function consider(text, page, anchor) {
        if (!canonical(text).includes(query) || ++hits > max) return;
        const match = text.toLowerCase().indexOf(rawQuery.toLowerCase());
        const begin = match < 0 ? 0 : Math.max(0, match - 13);
        const excerpt = text.slice(begin, begin + 53).replace(/\s+/g, " ");
        const a = link("", readerRoute(book, page, anchor), "find-result");
        a.append(make("strong", "", `PDF 第 ${page} 页`),
          make("span", "", `${begin ? "…" : ""}${excerpt}${text.length > begin + 53 ? "…" : ""}`));
        a.addEventListener("click", () => { pendingHit = anchor; });
        results.append(a);
      }
      try {
        if (book.searchIndex) {
          const entries = await readAsset(`search/${book.id}`, book.searchIndex);
          if (!current()) return;
          for (const [page, anchor, text] of entries) consider(text, page, anchor);
        } else {
          for (let n = 0; n < book.chunkCount; n += 4) {
            const batch = await Promise.all(Array.from({length: Math.min(4, book.chunkCount - n)},
              (_, i) => readChunk(book, n + i)));
            if (!current()) return;
            for (const blocks of batch) walk(blocks, block => consider(block.search || block.t || "", block.p, block.id));
          }
        }
        status.textContent = hits > max ? `${hits} 处匹配，显示前 ${max} 处。` : hits ? `${hits} 处匹配` : "本书没有找到这段文字。";
      } catch {
        if (current()) status.textContent = "有正文段落加载失败，请再试一次。";
      }
    });
    return region;
  }
  function makeReader(book) {
    const reader = { book, lo: null, hi: null, page: book.start, token: 0, blocks: [],
      loadingNext: null, loadingPrevious: null, positioned: false };
    reader.shell = make("div", "reader");
    reader.panel = make("aside", "reader-panel");
    reader.panel.id = "reader-panel";
    reader.panel.setAttribute("aria-label", "当前书目的目录与搜索");
    reader.directory = directory(reader);
    reader.find = findInBook(reader);
    reader.panel.append(reader.directory, reader.find);
    const main = make("main", "reader-main");
    const column = make("article", "reading-column");
    const heading = make("header", "book-heading");
    const meta = make("div", "reading-meta");
    meta.append(make("span", "", [book.author, book.category, `${book.pages} 页`].filter(Boolean).join(" · ")));
    const versions = titles.get(shelfKey(book));
    if (versions.length > 1) {
      const select = make("select", "edition-select");
      select.setAttribute("aria-label", "阅读版本");
      for (const version of versions) {
        const opt = make("option", "", version.edition);
        opt.value = version.id;
        select.append(opt);
      }
      select.value = book.id;
      select.addEventListener("change", () => setRoute(readerRoute(byId.get(select.value))));
      meta.append(select);
    } else if (book.edition) meta.append(make("span", "", book.edition));
    reader.metadataSource = originalLink(book, book.start, "原页", "source-inline");
    meta.append(reader.metadataSource);
    if (!sourceUrl(book)) meta.append(make("span", "original-note", "网页版 · 原版 PDF 暂未公开"));
    heading.append(make("p", "eyebrow", `${book.number} / 天涯藏书`), make("h1", "", book.title), meta);
    reader.head = heading;
    reader.before = make("div", "chunk-tool");
    reader.body = make("div", "body-content");
    reader.after = make("div", "chunk-end");
    column.append(heading, reader.before, reader.body, reader.after);
    main.append(column);
    reader.shell.append(reader.panel, main);
    reader.observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting) && reader.positioned) more(reader);
    }, { rootMargin: "300px" });
    // Request scan images only near the viewport; distant pages must not queue ahead of a jump.
    reader.imageObserver = new IntersectionObserver(entries => {
      for (const {target, isIntersecting} of entries) {
        if (!isIntersecting || active !== reader || !target.isConnected || !target.dataset.src) continue;
        target.src = target.dataset.src;
        delete target.dataset.src;
        reader.imageObserver.unobserve(target);
      }
    }, {rootMargin: "180px"});
    app.replaceChildren(reader.shell);
    setPanel(reader, narrow.matches ? "" : "contents", true);
    tools.hidden = false;
    progressBar.hidden = false;
    document.title = `${book.title} · 天涯书架`;
    return reader;
  }
  function showImage(reader, block) {
    const viewer = $("#image-dialog");
    const big = $("#image-large");
    big.src = block.src;
    big.alt = `PDF 第 ${block.p} 页${block.k === "figure" ? "插图" : "原版版面"}`;
    setSourceLink($("#image-source"), sourceUrl(reader.book, block.p), `打开 PDF 第 ${block.p} 页`);
    viewer.showModal();
    viewer.scrollTop = 0;
  }
  function renderBlock(reader, block) {
    let el;
    if (block.k === "h") el = make("h2", "chapter", block.t);
    else if (block.k === "meta" || block.k === "reply") {
      el = make("div", "reply");
      const meta = make("div", "post-meta");
      if (block.owner) el.classList.add("owner-post");
      meta.append(make("span", "", block.owner ? `楼主 · ${block.floor} 楼` : block.floor != null ? `${block.floor} 楼` : "发帖"),
        make("strong", "", block.author), make("time", "", block.date));
      el.append(meta);
      for (const child of block.body || []) el.append(renderBlock(reader, child));
    } else if (block.src) {
      const hint = block.k === "figure" ? "插图" : block.reason === "版式复杂" ? "保留原页版式" : "原页图像";
      const alt = `PDF 第 ${block.p} 页 · ${hint}`;
      el = make("figure", "body-figure");
      const zoom = button("", "figure-button", () => showImage(reader, block));
      zoom.setAttribute("aria-label", `放大${alt}`);
      const image = make("img");
      image.width = block.w;
      image.height = block.h;
      image.alt = alt;
      image.decoding = "async";
      image.dataset.src = block.src;
      zoom.append(image);
      const cap = make("figcaption", "", alt);
      cap.append(originalLink(reader.book, block.p, "打开原页 ↗", "source-inline"));
      el.append(zoom, cap);
    } else el = make("p", "", block.t);
    el.id = block.id;
    el.dataset.p = block.p;
    if (block.e && block.e !== block.p) el.dataset.end = block.e;
    return el;
  }
  function updateControls(reader) {
    reader.before.replaceChildren();
    reader.before.hidden = reader.lo === null || reader.lo === 0;
    if (reader.coverHidden) {
      reader.before.hidden = false;
      reader.before.append(button(`查看正文前的 ${reader.book.start - 1} 页`, "tool",
        () => setRoute(readerRoute(reader.book, 1))));
    } else if (!reader.before.hidden) reader.before.append(button("加载上一段", "tool", () => more(reader, -1)));
    reader.after.replaceChildren();
    if (reader.hi === null) { reader.after.hidden = true; return; }
    reader.after.hidden = false;
    if (reader.hi + 1 < reader.book.chunkCount) {
      reader.after.append(button("继续加载正文", "tool", () => more(reader)));
    } else reader.after.textContent = "本书已读到末尾";
  }
  function insertChunk(reader, blocks, previous = false) {
    const frag = document.createDocumentFragment();
    for (const block of blocks) frag.append(renderBlock(reader, block));
    if (previous) reader.body.prepend(frag); else reader.body.append(frag);
    indexVisibleBlocks(reader);
  }
  function indexVisibleBlocks(reader) {
    reader.blocks = [...reader.body.querySelectorAll("[data-p]")].filter(el => !el.closest("[hidden]"));
    for (const image of reader.body.querySelectorAll("img[data-src]")) {
      if (!image.closest("[hidden]")) reader.imageObserver.observe(image);
    }
  }
  async function more(reader, direction = 1) {
    if (active !== reader || reader.hi === null || !reader.positioned) return;
    const loading = direction === 1 ? "loadingNext" : "loadingPrevious";
    const index = direction === 1 ? reader.hi + 1 : reader.lo - 1;
    if (reader[loading] !== null || index < 0 || index >= reader.book.chunkCount) return;
    const token = reader.token;
    const control = direction === 1 ? reader.after : reader.before;
    reader[loading] = index;
    control.textContent = "正在加载正文…";
    try {
      const blocks = await readChunk(reader.book, index);
      if (active !== reader || reader.token !== token) return;
      const first = direction === -1 ? reader.body.firstElementChild : null;
      const previousTop = first?.getBoundingClientRect().top;
      insertChunk(reader, blocks, direction === -1);
      if (direction === 1) reader.hi = index; else reader.lo = index;
      updateControls(reader);
      if (first) window.scrollBy(0, first.getBoundingClientRect().top - previousTop);
      if (direction === 1) {
        reader.observer.unobserve(reader.after);
        reader.observer.observe(reader.after);
      }
    } catch {
      if (active === reader && reader.token === token) {
        reader.observer.unobserve(reader.after);
        control.replaceChildren(button("正文未加载，重试", "tool", () => more(reader, direction)));
      }
    } finally {
      if (reader.token === token) reader[loading] = null;
    }
  }
  function showSource(reader, page) {
    if (reader.labelPage === page) return;
    reader.labelPage = page;
    for (const anchor of [sourceButton, reader.metadataSource]) {
      setSourceLink(anchor, sourceUrl(reader.book, page), `打开 PDF 第 ${page} 页`);
    }
    reader.metadataSource.textContent = `原页 · ${page}`;
    const bar = $("span", progressBar);
    bar.style.width = `${100 * page / reader.book.pages}%`;
    const sectionLinks = [...reader.directory.querySelectorAll("[data-page]")];
    const current = sectionLinks.filter(el => Number(el.dataset.page) <= page &&
      (!el.dataset.end || page <= Number(el.dataset.end))).sort((a, b) =>
      Number(b.dataset.page) - Number(a.dataset.page))[0];
    if (reader.selected !== current) {
      reader.selected?.removeAttribute("aria-current");
      current?.setAttribute("aria-current", "location");
      reader.selected = current;
    }
  }
  function persist(reader, page, el) {
    showSource(reader, page);
    const last = state.positions[reader.book.id];
    const id = el?.id || reader.book.pageMap[page]?.[1] || "";
    if (state.last !== reader.book.id || last?.p !== page || last?.id !== id) {
      state.positions[reader.book.id] = {p: page, id};
      state.last = reader.book.id;
      save();
    }
  }
  function atBookEnd(reader) {
    return reader.hi === reader.book.chunkCount - 1 &&
      window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 2;
  }
  function readingLine() {
    return $(".site-head").getBoundingClientRect().bottom + 24;
  }
  function locate(reader) {
    if (!reader?.positioned || !reader.blocks.length) return null;
    if (reader.tailJump) {
      const {el, page, scrollY} = reader.tailJump;
      if (Math.abs(window.scrollY - scrollY) < 3 && atBookEnd(reader)) return {el, page};
      reader.tailJump = null;
    }
    if (atBookEnd(reader)) {
      const el = reader.blocks.at(-1);
      return {el, page: Number(el.dataset.end || el.dataset.p)};
    }
    const y = readingLine();
    let low = 0, high = reader.blocks.length - 1;
    while (low < high) {
      const mid = (low + high + 1) >>> 1;
      if (reader.blocks[mid].getBoundingClientRect().top <= y) low = mid;
      else high = mid - 1;
    }
    const el = reader.blocks[low];
    const same = el.id === reader.requested?.id && Number(el.dataset.end || el.dataset.p) >= reader.requested.p;
    return { el, page: same ? reader.requested.p : Number(el.dataset.p) };
  }
  function onScroll() {
    if (scrollFrame) return;
    scrollFrame = requestAnimationFrame(() => {
      scrollFrame = 0;
      const reader = active;
      if (!reader || reader.moving) return;
      const pos = locate(reader);
      if (pos) persist(reader, pos.page, pos.el);
    });
  }
  function setRoute(url) {
    if (location.hash !== url) {
      try { history.pushState(null, "", url); }
      catch { location.hash = url; return; }
    }
    route();
  }
  async function openReader(book, requestedPage, anchor, hit, ticket) {
    const old = active;
    const changed = old?.book.id !== book.id;
    if (changed) {
      old?.observer.disconnect();
      old?.imageObserver.disconnect();
      active = makeReader(book);
    }
    const reader = active;
    const token = ++reader.token;
    reader.loadingNext = reader.loadingPrevious = null;
    reader.moving = true;
    reader.tailJump = null;
    const stored = !requestedPage && positionOf(book);
    const page = Math.min(book.pages, Math.max(1, requestedPage || stored?.p || book.start));
    const fresh = !requestedPage && !stored;
    const containingPage = /^p(\d+)-/.exec(anchor || stored?.id || "")?.[1];
    const index = containingPage && Number(containingPage) <= book.pages ?
      Math.floor((Number(containingPage) - 1) / 20) : book.pageMap[page][0];
    const target = anchor || stored?.id || book.pageMap[page][1];
    reader.requested = { id: target, p: page };
    showSource(reader, page);
    if (narrow.matches && !changed) setPanel(reader, "", true);
    try {
      let el = document.getElementById(target);
      if (reader.lo === null || (!el && (index < reader.lo || index > reader.hi))) {
        reader.positioned = false;
        reader.coverHidden = false;
        reader.observer.disconnect();
        reader.imageObserver.disconnect();
        reader.before.hidden = reader.after.hidden = true;
        reader.body.replaceChildren(make("p", "find-status", "正在打开正文…"));
        const blocks = await readChunk(book, index);
        if (active !== reader || ticket !== navigation || token !== reader.token) return;
        reader.body.replaceChildren();
        insertChunk(reader, blocks);
        reader.lo = reader.hi = index;
        updateControls(reader);
        el = document.getElementById(target);
      }
      $(".hit", reader.body)?.classList.remove("hit");
      if (hit && el) el.classList.add("hit");
      if (fresh && reader.blocks[0]?.id !== target) {
        const stop = reader.blocks.findIndex(block => block.id === target);
        if (stop > 0) {
          for (const part of [...reader.body.children]) {
            if (part.id === target || part.contains(el)) break;
            part.hidden = true;
          }
          reader.coverHidden = true;
          indexVisibleBlocks(reader);
        }
      } else if (!fresh) {
        for (const part of reader.body.children) part.hidden = false;
        reader.coverHidden = false;
        indexVisibleBlocks(reader);
      }
      updateControls(reader);
      if (el && !fresh) {
        el.scrollIntoView({block: "start"});
        // Close to the end, the viewport cannot always put the requested paragraph at the top.
        if (atBookEnd(reader) && el.getBoundingClientRect().top > readingLine()) {
          reader.tailJump = {el, page, scrollY: window.scrollY};
        }
      } else window.scrollTo(0, 0);
      persist(reader, page, el);
      reader.positioned = true;
      reader.observer.observe(reader.after);
      requestAnimationFrame(() => { if (reader.token === token) reader.moving = false; });
    } catch {
      if (active !== reader || ticket !== navigation) return;
      reader.lo = reader.hi = null;
      reader.moving = false;
      const message = make("p", "", "无法打开这部分正文。");
      reader.body.replaceChildren(message, button("重试", "tool", route),
        originalLink(book, page, "打开 PDF 原页 ↗", "source-inline"));
    }
  }
  function route() {
    const next = ++navigation;
    const match = location.hash.match(/^#read\/([\w-]+)(?:\/(\d{1,6})(?:\/(p[\d-]+(?:-r\d+)*))?)?$/);
    const book = match && byId.get(match[1]);
    const hit = pendingHit;
    pendingHit = "";
    if (book) openReader(book, Number(match[2]) || 0, match[3], hit, next);
    else {
      active?.observer.disconnect();
      active?.imageObserver.disconnect();
      active = null;
      shelf();
    }
  }
  function rerenderFont(delta) {
    const before = active && locate(active);
    const offset = before?.el.getBoundingClientRect().top;
    state.font = Math.max(15, Math.min(30, state.font + delta));
    applyPrefs();
    if (before) window.scrollBy(0, before.el.getBoundingClientRect().top - offset);
    save();
  }

  $("#theme-tool").addEventListener("click", updateTheme);
  $("#type-tool").addEventListener("click", () => $("#type-dialog").showModal());
  for (const el of document.querySelectorAll("[data-font]")) el.addEventListener("click", () => rerenderFont(Number(el.dataset.font)));
  for (const el of tools.querySelectorAll("[data-panel]")) {
    el.addEventListener("click", () => { if (active) setPanel(active, el.dataset.panel); });
  }
  narrow.addEventListener("change", () => { if (active) setPanel(active, narrow.matches ? "" : "contents", true); });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && active?.panelMode && narrow.matches && !document.querySelector("dialog[open]")) {
      setPanel(active, "", true);
    }
  });
  document.addEventListener("click", event => {
    const anchor = event.target.closest?.("a[href^='#']");
    if (!anchor || event.defaultPrevented || event.button !== 0 ||
        event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    setRoute(anchor.getAttribute("href"));
  });
  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("hashchange", route);
  window.addEventListener("pagehide", save);
  applyPrefs();
  if (bookFiles.length) route();
  else app.replaceChildren(make("p", "loading", "未找到书库数据，请保留网页和 assets 目录。"));
})();
