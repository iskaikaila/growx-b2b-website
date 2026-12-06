const rows = document.querySelector('#rows');
const summary = document.querySelector('#summary');
const refreshButton = document.querySelector('#refresh');
const catalog = new Map(Object.entries(JSON.parse(document.querySelector('#catalog')?.textContent || '{}')));
let refreshSequence = 0;

function validRecord(item) {
  return item && ['id', 'name', 'email', 'product', 'message', 'created_at'].every(k => typeof item[k] === 'string')
    && (item.is_read === 0 || item.is_read === 1);
}

async function refresh() {
  const sequence = ++refreshSequence;
  refreshButton.disabled = true;
  try {
    const response = await fetch('/api/admin/inquiries', {credentials: 'same-origin'});
    if (sequence !== refreshSequence) return;
    if (response.status === 401 || response.status === 403) {
      rows.replaceChildren();
      summary.textContent = '无权读取，请使用获授权的商家账号登录后刷新';
      return;
    }
    if (response.status !== 200) {
      rows.replaceChildren();
      summary.textContent = '询盘服务暂不可用，请稍后刷新';
      return;
    }
    const items = await response.json();
    if (sequence !== refreshSequence) return;
    if (!Array.isArray(items) || items.length > 100 || !items.every(validRecord)) throw new Error('Unexpected record response');
    summary.textContent = '最近 ' + items.length + ' 条询盘 · 未读 ' + items.filter(x => !x.is_read).length;
    rows.replaceChildren();
    for (const item of items) {
      const card = document.createElement('article');
      const title = document.createElement('h2');
      title.textContent = item.name;
      card.append(title);
      const product = catalog.has(item.product) ? catalog.get(item.product) + ' (' + item.product + ')' : item.product;
      for (const value of [item.email, product || '通用询盘', item.message, item.id, item.created_at, item.is_read ? '已读' : '未读']) {
        const line = document.createElement('p');
        line.textContent = value;
        card.append(line);
      }
      if (!item.is_read) {
        const button = document.createElement('button');
        button.textContent = '标记已读';
        button.onclick = async () => {
          button.disabled = true;
          try {
            const response = await fetch('/api/admin/read', {
              method: 'POST', credentials: 'same-origin',
              headers: {'Content-Type': 'application/json'},
              body: JSON.stringify({id: item.id})
            });
            if (response.status === 401 || response.status === 403) {
              rows.replaceChildren();
              summary.textContent = '无权更新，请使用获授权的商家账号重新登录';
            } else if (response.status === 404) {
              summary.textContent = '该询盘已不存在，请刷新列表';
            } else if (response.status === 400 || response.status === 413) {
              summary.textContent = '更新请求无效，请刷新列表';
            } else if (response.status !== 200) {
              summary.textContent = '更新结果未确认，可重试标记已读或刷新列表';
            } else {
              const receipt = await response.json();
              if (!receipt || receipt.id !== item.id) throw new Error('Unexpected receipt');
              await refresh();
            }
          } catch {
            summary.textContent = '更新结果未确认，可重试标记已读或刷新列表';
          } finally { button.disabled = false; }
        };
        card.append(button);
      }
      rows.append(card);
    }
  } catch {
    if (sequence === refreshSequence) {
      rows.replaceChildren();
      summary.textContent = '询盘列表读取失败，请稍后刷新';
    }
  } finally {
    if (sequence === refreshSequence) refreshButton.disabled = false;
  }
}
refreshButton.onclick = refresh;
refresh();
