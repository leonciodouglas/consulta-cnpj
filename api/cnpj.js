// Endpoint Serverless (Vercel) para Consulta de CNPJ por Número ou por Nome da Empresa
//   GET /api/cnpj?cnpj=47960950000121
//   GET /api/cnpj?nome=Magazine+Luiza&cidade=Franca

const UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36';

function limparCnpj(v) {
  return String(v || '').replace(/\D/g, '');
}

function validarCnpjDv(cnpj) {
  const c = limparCnpj(cnpj);
  if (c.length !== 14 || /^(\d)\1+$/.test(c) || c.slice(8, 12) === '0000') return false;
  const p1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2];
  const p2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2];
  let s1 = 0;
  for (let i = 0; i < 12; i++) s1 += Number(c[i]) * p1[i];
  const d1 = s1 % 11 < 2 ? 0 : 11 - (s1 % 11);
  let s2 = 0;
  for (let i = 0; i < 13; i++) s2 += Number(c[i]) * p2[i];
  const d2 = s2 % 11 < 2 ? 0 : 11 - (s2 % 11);
  return c.slice(12) === `${d1}${d2}`;
}

function semAcentos(str) {
  return String(str || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toUpperCase();
}

function normalizarReceitaWs(d) {
  const qsa = (d.qsa || []).map((s) => ({
    nome_socio: s.nome || '',
    cnpj_cpf_do_socio: s.qual || 'Não informado',
    qualificacao_socio: s.qual || '',
    data_entrada_sociedade: '',
    faixa_etaria: '',
  }));
  return {
    cnpj: limparCnpj(d.cnpj || ''),
    razao_social: d.nome || '',
    nome_fantasia: d.fantasia || '',
    descricao_situacao_cadastral: d.situacao || '',
    data_situacao_cadastral: d.data_situacao || '',
    data_inicio_atividade: d.abertura || '',
    cnae_fiscal_descricao: (d.atividade_principal && d.atividade_principal[0] && d.atividade_principal[0].text) || '',
    cnaes_secundarios: (d.atividades_secundarias || []).map((a) => ({ codigo: a.code, descricao: a.text })),
    logradouro: d.logradouro || '',
    numero: d.numero || '',
    complemento: d.complemento || '',
    bairro: d.bairro || '',
    municipio: d.municipio || '',
    uf: d.uf || '',
    cep: limparCnpj(d.cep || ''),
    ddd_telefone_1: d.telefone || '',
    ddd_telefone_2: '',
    email: d.email || '',
    capital_social: d.capital_social || 0,
    natureza_juridica: d.natureza_juridica || '',
    porte: d.porte || '',
    qsa,
  };
}

async function consultarPorNumero(cnpj) {
  const limpo = limparCnpj(cnpj);
  // 1. BrasilAPI (principal)
  try {
    const r = await fetch(`https://brasilapi.com.br/api/cnpj/v1/${limpo}`, {
      headers: { 'User-Agent': UA, Accept: 'application/json' },
    });
    if (r.ok) {
      const dados = await r.json();
      return { ok: true, dados, fonte: 'BrasilAPI' };
    }
    if (r.status === 404) {
      return { ok: false, status: 404, error: 'CNPJ não encontrado na base da Receita Federal.' };
    }
  } catch (_) {}

  // 2. ReceitaWS (fallback)
  try {
    const r2 = await fetch(`https://receitaws.com.br/v1/cnpj/${limpo}`, {
      headers: { 'User-Agent': UA, Accept: 'application/json' },
    });
    if (r2.ok) {
      const d2 = await r2.json();
      if (d2 && d2.status !== 'ERROR') {
        return { ok: true, dados: normalizarReceitaWs(d2), fonte: 'ReceitaWS' };
      }
    }
  } catch (_) {}

  return { ok: false, status: 502, error: 'Não foi possível consultar este CNPJ no momento. Tente novamente em instantes.' };
}

function extrairCnpjsDeHtml(rawHtml) {
  let texto = String(rawHtml || '');
  try {
    texto = decodeURIComponent(texto);
  } catch (_) {
    texto = texto.replace(/%2F/gi, '/').replace(/%3A/gi, ':');
  }

  const regexes = [
    /\d{2}\.\d{3}\.\d{3}\/\d{4}-\d{2}/g,
    /\d{8}\/\d{4}-\d{2}/g,
    /(?:cnpj|office|empresa|empresas|consulta)[/=-](\d{14})/gi,
    /(?<!\d)(\d{8}00\d{4})(?!\d)/g,
    /(?<!\d)(\d{14})(?=[/"'&?#\s<>])/g,
  ];

  const achados = [];
  for (const rx of regexes) {
    let m;
    while ((m = rx.exec(texto)) !== null) {
      const candidato = limparCnpj(m[1] || m[0]);
      if (/^(2024|2025|2026|2027)/.test(candidato)) continue;
      if (validarCnpjDv(candidato) && !achados.includes(candidato)) {
        achados.push(candidato);
      }
    }
  }
  return achados;
}

async function buscarPorNome(nome, cidadeUf) {
  const consultas = [];
  if (cidadeUf) consultas.push(`${nome} ${cidadeUf} CNPJ`);
  consultas.push(`${nome} CNPJ`);

  const cnpjs = [];
  for (const termo of consultas) {
    const q = encodeURIComponent(termo);
    const urls = [
      `https://www.bing.com/search?q=${q}`,
      `https://br.search.yahoo.com/search?p=${q}`,
    ];
    for (const url of urls) {
      try {
        const r = await fetch(url, { headers: { 'User-Agent': UA } });
        if (r.ok) {
          const html = await r.text();
          for (const c of extrairCnpjsDeHtml(html)) {
            if (!cnpjs.includes(c)) cnpjs.push(c);
          }
        }
      } catch (_) {}
      if (cnpjs.length >= 6) break;
    }
    if (cnpjs.length >= 3) break;
  }

  const lote = cnpjs.slice(0, 8);
  if (!lote.length) return [];

  const promessas = lote.map(async (c) => {
    const res = await consultarPorNumero(c);
    return res.ok ? res.dados : null;
  });
  const empresas = (await Promise.all(promessas)).filter(Boolean);

  const palavrasNome = semAcentos(nome).split(/\s+/).filter((p) => p.length >= 2);
  const palavrasLocal = semAcentos(cidadeUf).split(/\s+/).filter((p) => p.length >= 2);

  function pontuar(emp) {
    const alvoNome = semAcentos(`${emp.razao_social || ''} ${emp.nome_fantasia || ''}`);
    const alvoLocal = semAcentos(`${emp.municipio || ''} ${emp.uf || ''}`);
    let pts = 0;
    for (const p of palavrasNome) if (alvoNome.includes(p)) pts += 2;
    for (const p of palavrasLocal) if (alvoLocal.includes(p)) pts += 3;
    const ativa = String(emp.descricao_situacao_cadastral || '').toUpperCase().includes('ATIVA') ? 1 : 0;
    return pts * 10 + ativa;
  }

  empresas.sort((a, b) => pontuar(b) - pontuar(a));
  return empresas;
}

function send(res, status, body) {
  res.statusCode = status;
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store');
  res.end(JSON.stringify(body));
}

module.exports = async (req, res) => {
  const query = req.query || Object.fromEntries(new URL(req.url, 'http://localhost').searchParams);
  const cnpjParam = String(query.cnpj || '').trim();
  const nomeParam = String(query.nome || '').trim();
  const cidadeParam = String(query.cidade || '').trim();

  if (cnpjParam) {
    const limpo = limparCnpj(cnpjParam);
    if (!validarCnpjDv(limpo)) {
      return send(res, 400, { error: 'CNPJ inválido. Verifique os 14 dígitos informados.' });
    }
    const r = await consultarPorNumero(limpo);
    if (!r.ok) return send(res, r.status || 502, { error: r.error });
    return send(res, 200, { modo: 'cnpj', fonte: r.fonte, empresa: r.dados });
  }

  if (nomeParam) {
    const empresas = await buscarPorNome(nomeParam, cidadeParam);
    return send(res, 200, { modo: 'nome', empresas });
  }

  return send(res, 400, { error: 'Informe um número de CNPJ ou o nome da empresa.' });
};
