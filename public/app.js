const $ = (id) => document.getElementById(id);

let currentCompany = null;
let history = [];
try {
  history = JSON.parse(localStorage.getItem('cnpj_hist') || '[]');
} catch (_) {}

function fmtCnpj(v) {
  const d = String(v || '').replace(/\D/g, '');
  if (d.length === 14) {
    return `${d.slice(0, 2)}.${d.slice(2, 5)}.${d.slice(5, 8)}/${d.slice(8, 12)}-${d.slice(12)}`;
  }
  return v || 'N/A';
}

function fmtTel(v) {
  const t = String(v || '').trim();
  if (!t) return 'Não informado';
  const d = t.replace(/\D/g, '');
  if (d.length === 11) return `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`;
  if (d.length === 10) return `(${d.slice(0, 2)}) ${d.slice(2, 6)}-${d.slice(6)}`;
  return t;
}

function fmtCep(v) {
  const d = String(v || '').replace(/\D/g, '');
  return d.length === 8 ? `${d.slice(0, 5)}-${d.slice(5)}` : (v || 'Não informado');
}

function fmtMoeda(v) {
  const n = Number(v);
  if (!Number.isFinite(n)) return v || 'Não informado';
  return n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

function showStatus(msg, isError = false) {
  const box = $('statusMsg');
  if (!msg) {
    box.hidden = true;
    return;
  }
  box.hidden = false;
  box.textContent = msg;
  box.className = isError ? 'status-msg error' : 'status-msg';
}

function addHistory(emp) {
  const cnpj = String(emp.cnpj || '').replace(/\D/g, '');
  if (!cnpj) return;
  history = history.filter((h) => h.cnpj !== cnpj);
  history.unshift({ cnpj, razao: emp.razao_social || 'Empresa' });
  history = history.slice(0, 8);
  localStorage.setItem('cnpj_hist', JSON.stringify(history));
  renderHistory();
}

function renderHistory() {
  const card = $('historyCard');
  const list = $('historyList');
  if (!history.length) {
    card.hidden = true;
    return;
  }
  card.hidden = false;
  list.innerHTML = '';
  for (const h of history) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'chip';
    btn.textContent = `${fmtCnpj(h.cnpj)} — ${h.razao.slice(0, 28)}`;
    btn.addEventListener('click', () => {
      $('termo').value = fmtCnpj(h.cnpj);
      consultar(h.cnpj, '');
    });
    list.appendChild(btn);
  }
}

// Abas
document.querySelectorAll('.tab').forEach((btn) => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach((b) => b.classList.remove('active'));
    document.querySelectorAll('.tab-panel').forEach((p) => (p.hidden = true));
    btn.classList.add('active');
    $(btn.dataset.tab).hidden = false;
  });
});

// Exemplos rápidos
document.querySelectorAll('[data-q]').forEach((btn) => {
  btn.addEventListener('click', () => {
    $('termo').value = btn.dataset.q;
    consultar(btn.dataset.q, $('cidade').value.trim());
  });
});

$('searchForm').addEventListener('submit', (e) => {
  e.preventDefault();
  consultar($('termo').value.trim(), $('cidade').value.trim());
});

async function consultar(termo, cidade) {
  if (!termo) return;
  const temLetras = /[A-Za-zÀ-ÿ]/.test(termo);
  const digitos = termo.replace(/\D/g, '');

  $('searchBtn').disabled = true;
  $('companyCard').hidden = true;

  try {
    if (!temLetras) {
      $('nameResultsCard').hidden = true;
      if (digitos.length !== 14) {
        showStatus('CNPJ inválido! Digite os 14 números do CNPJ ou escreva o nome da empresa.', true);
        return;
      }
      showStatus('🔄 Consultando dados oficiais da empresa na Receita Federal...');
      const r = await fetch(`/api/cnpj?cnpj=${encodeURIComponent(digitos)}`);
      const data = await r.json();
      if (!r.ok) throw new Error(data.error || 'Erro na consulta.');
      showStatus('');
      renderCompany(data.empresa, data.fonte);
    } else {
      showStatus(`🔎 Procurando empresas com o nome "${termo}"...`);
      const params = new URLSearchParams({ nome: termo, cidade: cidade || '' });
      const r = await fetch(`/api/cnpj?${params}`);
      const data = await r.json();
      if (!r.ok) throw new Error(data.error || 'Erro na busca por nome.');
      const lista = data.empresas || [];
      if (!lista.length) {
        $('nameResultsCard').hidden = true;
        showStatus('⚠️ Nenhuma empresa encontrada com esse nome. Tente informar a Cidade/UF ou um nome mais específico.', true);
        return;
      }
      showStatus('');
      if (lista.length === 1) {
        $('nameResultsCard').hidden = true;
        renderCompany(lista[0], 'BrasilAPI (Busca por Nome)');
      } else {
        renderNameList(lista);
      }
    }
  } catch (err) {
    showStatus('❌ ' + err.message, true);
  } finally {
    $('searchBtn').disabled = false;
  }
}

function renderNameList(lista) {
  const card = $('nameResultsCard');
  const box = $('nameResultsList');
  $('nameResultsTitle').textContent = `🏢 ${lista.length} empresas encontradas`;
  box.innerHTML = '';
  for (const emp of lista) {
    const item = document.createElement('div');
    item.className = 'company-item';

    const info = document.createElement('div');
    const title = document.createElement('div');
    title.className = 'title';
    title.textContent = emp.razao_social + (emp.nome_fantasia ? ` (${emp.nome_fantasia})` : '');

    const sub = document.createElement('div');
    sub.className = 'sub';
    const local = [emp.municipio, emp.uf].filter(Boolean).join('/');
    sub.textContent = `📄 ${fmtCnpj(emp.cnpj)}  ·  📍 ${local || 'N/A'}  ·  📞 ${fmtTel(emp.ddd_telefone_1)}  ·  Situação: ${emp.descricao_situacao_cadastral || 'N/A'}`;

    info.append(title, sub);

    const btn = document.createElement('button');
    btn.type = 'button';
    btn.textContent = '🔍 Ver Sócios e Detalhes';
    btn.addEventListener('click', () => {
      renderCompany(emp, 'BrasilAPI (Busca por Nome)');
      $('companyCard').scrollIntoView({ behavior: 'smooth' });
    });

    item.append(info, btn);
    box.appendChild(item);
  }
  card.hidden = false;
}

function cell(label, value) {
  const div = document.createElement('div');
  div.className = 'info-cell';
  const sp = document.createElement('span');
  sp.textContent = label;
  const st = document.createElement('strong');
  st.textContent = value || 'Não informado';
  div.append(sp, st);
  return div;
}

function renderCompany(emp, fonte) {
  currentCompany = emp;
  addHistory(emp);

  $('empRazao').textContent = '🏢 ' + (emp.razao_social || 'Sem Razão Social');
  $('empFantasia').textContent = emp.nome_fantasia ? `📛 Nome Fantasia: ${emp.nome_fantasia}` : '';
  const sit = String(emp.descricao_situacao_cadastral || 'N/A').toUpperCase();
  $('empSituacao').textContent = sit;
  $('empSituacao').className = 'badge ' + (sit.includes('ATIVA') ? 'ativa' : 'inativa');
  $('empFonte').textContent = `Fonte: ${fonte || 'BrasilAPI'}`;

  $('mCnpj').textContent = fmtCnpj(emp.cnpj);
  $('mTel').textContent = fmtTel(emp.ddd_telefone_1);
  $('mEmail').textContent = emp.email || 'Não informado';
  $('mCapital').textContent = fmtMoeda(emp.capital_social);

  // Sócios
  const qsa = emp.qsa || [];
  $('countSocios').textContent = qsa.length;
  const sBox = $('sociosList');
  sBox.innerHTML = '';
  if (!qsa.length) {
    sBox.innerHTML = '<p class="muted">Nenhum sócio listado no quadro societário desta empresa (ex.: MEI / Empresário Individual).</p>';
  } else {
    for (const s of qsa) {
      const c = document.createElement('div');
      c.className = 'socio-card';
      const n = document.createElement('div');
      n.className = 'nome';
      n.textContent = '👤 ' + (s.nome_socio || 'N/A');
      const q = document.createElement('div');
      q.className = 'qual';
      q.textContent = '📌 ' + (s.qualificacao_socio || 'Sócio');
      const m = document.createElement('div');
      m.className = 'meta';
      m.textContent = `🔑 CPF/CNPJ: ${s.cnpj_cpf_do_socio || 'N/A'}` +
        (s.data_entrada_sociedade ? `  ·  📅 Entrada: ${s.data_entrada_sociedade}` : '') +
        (s.faixa_etaria ? `  ·  🎂 ${s.faixa_etaria}` : '');
      c.append(n, q, m);
      sBox.appendChild(c);
    }
  }

  // Endereço
  const eBox = $('enderecoBox');
  eBox.innerHTML = '';
  eBox.append(
    cell('Logradouro', `${emp.logradouro || ''}, ${emp.numero || ''}`),
    cell('Complemento', emp.complemento || 'N/A'),
    cell('Bairro', emp.bairro),
    cell('Cidade / UF', `${emp.municipio || ''}/${emp.uf || ''}`),
    cell('CEP', fmtCep(emp.cep)),
    cell('Telefone 1', fmtTel(emp.ddd_telefone_1)),
    cell('Telefone 2', fmtTel(emp.ddd_telefone_2)),
    cell('E-mail', emp.email),
  );

  // Atividade
  const aBox = $('atividadeBox');
  aBox.innerHTML = '';
  aBox.append(
    cell('CNAE Principal', emp.cnae_fiscal_descricao),
    cell('Natureza Jurídica', emp.natureza_juridica),
    cell('Porte', emp.porte || emp.descricao_porte),
    cell('Data de Abertura', emp.data_inicio_atividade),
    cell('Situação Cadastral', sit),
    cell('Data da Situação', emp.data_situacao_cadastral),
  );

  // JSON
  $('jsonBox').textContent = JSON.stringify(emp, null, 2);

  $('companyCard').hidden = false;
}

// Exportar CSV compatível com Excel (UTF-8 com BOM e separador ;)
$('btnDownloadCsv').addEventListener('click', () => {
  if (!currentCompany) return;
  const e = currentCompany;
  const sociosStr = (e.qsa || []).map((s) => `${s.nome_socio} (${s.qualificacao_socio || ''} - ${s.cnpj_cpf_do_socio || ''})`).join(' | ');
  const linhas = [
    ['Campo', 'Valor'],
    ['CNPJ', fmtCnpj(e.cnpj)],
    ['Razão Social', e.razao_social || ''],
    ['Nome Fantasia', e.nome_fantasia || ''],
    ['Situação', e.descricao_situacao_cadastral || ''],
    ['Data de Abertura', e.data_inicio_atividade || ''],
    ['Telefone 1', fmtTel(e.ddd_telefone_1)],
    ['Telefone 2', fmtTel(e.ddd_telefone_2)],
    ['E-mail', e.email || ''],
    ['Logradouro', `${e.logradouro || ''}, ${e.numero || ''}`],
    ['Complemento', e.complemento || ''],
    ['Bairro', e.bairro || ''],
    ['Cidade/UF', `${e.municipio || ''}/${e.uf || ''}`],
    ['CEP', fmtCep(e.cep)],
    ['CNAE Principal', e.cnae_fiscal_descricao || ''],
    ['Capital Social', fmtMoeda(e.capital_social)],
    ['Quadro Societário (Sócios)', sociosStr],
  ];
  const csv = '\uFEFF' + linhas.map((r) => r.map((v) => `"${String(v).replace(/"/g, '""')}"`).join(';')).join('\r\n');
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `CNPJ_${String(e.cnpj || '').replace(/\D/g, '')}.csv`;
  a.click();
});

$('btnDownloadJson').addEventListener('click', () => {
  if (!currentCompany) return;
  const blob = new Blob([JSON.stringify(currentCompany, null, 2)], { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `CNPJ_${String(currentCompany.cnpj || '').replace(/\D/g, '')}.json`;
  a.click();
});

renderHistory();
