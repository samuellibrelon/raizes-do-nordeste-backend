// Gera a coleção versionada sem incluir credenciais ou resultados de execução.
import { writeFileSync } from 'node:fs';

const folders = [];
const vm = (name) => `{{${name}}}`;
const route = (path) => `{{baseUrl}}/api/v1${path}`;
const quote = JSON.stringify;
const guid = '{{$guid}}';

function request(name, method, path, { code = 200, token, body, key, before, check = [], error } = {}) {
  const header = [];
  if (token) header.push({ key: 'Authorization', value: `Bearer ${vm(token)}` });
  if (body !== undefined) header.push({ key: 'Content-Type', value: 'application/json' });
  if (key) header.push({ key: 'Idempotency-Key', value: key });
  const assertions = [
    `pm.test('HTTP ${code}', () => pm.response.to.have.status(${code}));`,
    'const data = pm.response.json();',
    ...(error ? [`pm.test('Erro padronizado', () => { pm.expect(data.error).to.eql(${quote(error)}); pm.expect(data.requestId).to.eql(pm.response.headers.get('X-Request-ID')); });`] : []),
    ...check,
  ];
  return {
    name,
    request: { method, header, url: route(path), ...(body === undefined ? {} : { body: { mode: 'raw', raw: JSON.stringify(body, null, 2), options: { raw: { language: 'json' } } } }) },
    event: [...(before ? [{ listen: 'prerequest', script: { type: 'text/javascript', exec: before } }] : []),
      { listen: 'test', script: { type: 'text/javascript', exec: ['{', ...assertions, '}'] } }],
  };
}

const set = (key, value) => `pm.collectionVariables.set(${quote(key)}, ${value});`;
const assertion = (description, check) => `pm.test(${quote(description)}, () => ${check});`;
const namedFolder = (name, ...item) => folders.push({ name, item });
const login = (name, user, destination) => request(name, 'POST', '/auth/login', {
  body: { email: `${user}@example.com`, senha: vm('demoPassword') },
  check: [assertion('Token Bearer emitido', "pm.expect([data.tokenType, typeof data.accessToken, Boolean(data.accessToken)]).to.eql(['Bearer', 'string', true])"), set(destination, 'data.accessToken')],
});
const orderBody = (channel = 'APP', product = vm('cuscuzId'), unit = vm('recifeId')) => ({
  unidadeId: unit, canalPedido: channel, itens: [{ produtoId: product, quantidade: 1 }],
});
const makeOrder = (name, destination, token = 'clienteToken', channel = 'APP') => request(name, 'POST', '/pedidos', {
  code: 201, token, key: guid, body: orderBody(channel),
  check: [assertion('Canal e estado persistidos', `pm.expect([data.canalPedido, data.status]).to.eql([${quote(channel)}, 'AGUARDANDO_PAGAMENTO'])`), set(destination, 'data.id')],
});
const pay = (name, id, token, result, state, attempt, opts = {}) => request(name, 'POST', `/pedidos/${vm(id)}/pagamentos`, {
  token, key: guid, code: 201, ...opts,
  check: [assertion('Decisão, estado e número da tentativa', `pm.expect([data.resultado, data.statusPedido, data.numeroTentativa]).to.eql([${quote(result)}, ${quote(state)}, ${attempt}])`), ...(opts.check ?? [])],
});
const transition = (name, state, token, orderId = 'pedidoPrincipal') => request(name, 'PATCH', `/pedidos/${vm(orderId)}/status`, {
  token, body: { status: state }, check: [assertion('Etapa registrada', `pm.expect(data.status).to.eql(${quote(state)})`)],
});
const cancel = (name, id, token, reason) => request(name, 'POST', `/pedidos/${vm(id)}/cancelamentos`, {
  token, code: 201, body: { motivo: reason }, check: [assertion('Pedido cancelado', "pm.expect(data.status).to.eql('CANCELADO')")],
});

namedFolder('Autenticação',
  login('T01 Login válido', 'cliente', 'clienteToken'),
  login('Login do atendente', 'atendente', 'atendenteToken'),
  login('Login da cozinha', 'cozinha', 'cozinhaToken'),
  login('Login do gerente Recife', 'gerente', 'gerenteToken'),
  login('Login do gerente Caruaru', 'gerente-caruaru', 'estrangeiroToken'),
  login('Login da administração', 'matriz', 'matrizToken'),
  login('Login do TOTEM', 'totem', 'totemToken'),
  login('Login do cenário recusa e aprova', 'recusa-aprova', 'recusaToken'),
  login('Login do cenário duas recusas', 'duas-recusas', 'duasToken'),
  login('Login do cenário timeout com decisão', 'timeout-depois', 'timeoutToken'),
  login('Login do cenário indisponibilidade', 'indisponivel', 'indisponivelToken'),
  request('T02 Consultar pedidos sem token', 'GET', '/pedidos', { code: 401, error: 'NAO_AUTENTICADO' }),
  request('T03 Cliente consulta auditoria', 'GET', '/auditorias', { code: 403, token: 'clienteToken', error: 'SEM_PERMISSAO' }),
);

namedFolder('Unidades e catálogo',
  request('Listar unidades da região', 'GET', '/unidades?regiao=PE&limit=20', { check: [
    "const recife = data.items.find(u => u.nome === 'Recife Centro');",
    "const caruaru = data.items.find(u => u.nome === 'Caruaru Centro');",
    assertion('Seed das duas unidades disponível', 'pm.expect(Boolean(recife && caruaru)).to.eql(true)'), set('recifeId', 'recife.id'), set('caruaruId', 'caruaru.id'),
  ] }),
  request('T25 Consultar cardápio de Recife', 'GET', `/unidades/${vm('recifeId')}/cardapio`, { check: [
    "const prato = data.items.find(p => p.nome.startsWith('Cuscuz'));",
    "const suco = data.items.find(p => p.nome === 'Suco de cajá');",
    assertion('Oferta local tem preço e o suco está esgotado', "pm.expect([prato.preco, prato.disponivel, suco.disponivel]).to.eql(['12.90', true, false])"),
    set('cuscuzId', 'prato.produtoId'), set('sucoId', 'suco.produtoId'),
  ] }),
);

const { canalPedido: _, ...withoutChannel } = orderBody();
namedFolder('Validações',
  request('T04 Canal ausente', 'POST', '/pedidos', { code: 422, token: 'clienteToken', key: guid, body: withoutChannel, error: 'CAMPO_INVALIDO',
    check: [assertion('Campo ausente identificado', "pm.expect(data.details[0].field).to.eql('canalPedido')")] }),
  request('T05 Quantidade inválida', 'POST', '/pedidos', { code: 422, token: 'clienteToken', key: guid,
    body: { ...orderBody(), itens: [{ produtoId: vm('cuscuzId'), quantidade: 'dois' }] }, error: 'CAMPO_INVALIDO',
    check: [assertion('Quantidade inválida identificada', "pm.expect(data.details.map(d => d.field)).to.include('itens[0].quantidade')")] }),
  request('T07 Produto ou unidade inexistente', 'POST', '/pedidos', { code: 404, token: 'clienteToken', key: guid, body: orderBody('APP','00000000-0000-4000-8000-000000001111'), error: 'RECURSO_NAO_ENCONTRADO' }),
  request('T08 Estoque insuficiente', 'POST', '/pedidos', { code: 409, token: 'clienteToken', key: guid, body: orderBody('APP', vm('sucoId')), error: 'ESTOQUE_INSUFICIENTE' }),
  request('T16 Canal inválido', 'POST', '/pedidos', { code: 422, token: 'clienteToken', key: guid, body: orderBody('SMS'), error: 'CAMPO_INVALIDO' }),
);

namedFolder('Fluxo de aprovação e entrega',
  makeOrder('T06 Criar pedido APP e reservar', 'pedidoPrincipal'),
  request('T06.1 Conferir reserva antes do pagamento', 'GET', `/unidades/${vm('recifeId')}/estoques/movimentacoes?produtoId=${vm('cuscuzId')}&limit=100`, {
    token: 'gerenteToken', check: [assertion('Uma reserva e nenhuma baixa para este pedido', "pm.expect(data.items.filter(m => m.pedidoId === pm.collectionVariables.get('pedidoPrincipal')).map(m => [m.tipo, m.quantidade])).to.eql([['RESERVE', 1]])")],
  }),
  pay('T09 Aprovar na primeira tentativa', 'pedidoPrincipal', 'clienteToken', 'APROVADO', 'PAGAMENTO_APROVADO', 1),
  request('Consultar baixa de estoque', 'GET', `/unidades/${vm('recifeId')}/estoques/movimentacoes?produtoId=${vm('cuscuzId')}&limit=100`, {
    token: 'gerenteToken', check: [assertion('Uma baixa vinculada a este pedido', "pm.expect(data.items.filter(m => m.tipo === 'SALE' && m.pedidoId === pm.collectionVariables.get('pedidoPrincipal')).length).to.eql(1)")],
  }),
  request('T17 Cozinha tenta pular etapa', 'PATCH', `/pedidos/${vm('pedidoPrincipal')}/status`, { code: 409, token: 'cozinhaToken', body: { status: 'PRONTO' }, error: 'TRANSICAO_INVALIDA' }),
  transition('T14.1 Iniciar preparo', 'EM_PREPARO', 'cozinhaToken'),
  transition('T14.2 Concluir preparo', 'PRONTO', 'cozinhaToken'),
  transition('T14.3 Entregar', 'ENTREGUE', 'atendenteToken'),
  request('T15 Consultar auditoria de pedido', 'GET', `/auditorias?recursoId=${vm('pedidoPrincipal')}`, { token: 'gerenteToken',
    check: [assertion('Criação, pagamento e transições auditados', "pm.expect(data.items.map(e => e.acao)).to.include.members(['CRIAR_PEDIDO', 'RESULTADO_PAGAMENTO', 'MUDAR_STATUS'])")] }),
  request('T21 Consultar pedido de outra unidade', 'GET', `/pedidos/${vm('pedidoPrincipal')}`, { token: 'estrangeiroToken', code: 404, error: 'RECURSO_NAO_ENCONTRADO' }),
  request('T24 Bloquear cancelamento após entrega', 'POST', `/pedidos/${vm('pedidoPrincipal')}/cancelamentos`, { token: 'clienteToken', code: 409, body: { motivo: 'DESISTENCIA' }, error: 'TRANSICAO_INVALIDA' }),
);

namedFolder('Recusas e repetição',
  makeOrder('Preparar pedido para recusa e recuperação', 'pedidoRecusa', 'recusaToken'),
  pay('T10 Registrar primeira recusa', 'pedidoRecusa', 'recusaToken', 'RECUSADO', 'AGUARDANDO_PAGAMENTO', 1, {
    key: vm('chaveRecusa'), before: [set('chaveRecusa', "pm.variables.replaceIn('{{$guid}}')")], check: [set('primeiraTentativa', 'data.id')],
  }),
  pay('T18 Repetir a mesma tentativa recusada', 'pedidoRecusa', 'recusaToken', 'RECUSADO', 'AGUARDANDO_PAGAMENTO', 1, {
    key: vm('chaveRecusa'), check: [assertion('Mesmo registro de tentativa', "pm.expect(data.id).to.eql(pm.collectionVariables.get('primeiraTentativa'))")],
  }),
  pay('T11 Aprovar a segunda tentativa', 'pedidoRecusa', 'recusaToken', 'APROVADO', 'PAGAMENTO_APROVADO', 2),
  makeOrder('Preparar pedido para duas recusas', 'pedidoDuas', 'duasToken'),
  pay('Recusar a primeira de duas tentativas', 'pedidoDuas', 'duasToken', 'RECUSADO', 'AGUARDANDO_PAGAMENTO', 1),
  pay('T12 Recusar segunda tentativa e cancelar', 'pedidoDuas', 'duasToken', 'RECUSADO', 'CANCELADO', 2),
  request('Conferir liberação após recusas', 'GET', `/unidades/${vm('recifeId')}/estoques/movimentacoes?produtoId=${vm('cuscuzId')}&limit=100`, {
    token: 'gerenteToken', check: [assertion('Uma liberação e nenhuma saída de venda', "pm.expect(data.items.filter(m => m.pedidoId === pm.collectionVariables.get('pedidoDuas')).map(m => m.tipo)).to.have.members(['RESERVE', 'RELEASE'])")],
  }),
);

namedFolder('Falhas técnicas',
  makeOrder('Preparar pedido para timeout', 'pedidoTimeout', 'timeoutToken'),
  request('T19.1 Simular perda da resposta do gateway', 'POST', `/pedidos/${vm('pedidoTimeout')}/pagamentos`, {
    token: 'timeoutToken', key: vm('chaveTimeout'), before: [set('chaveTimeout', "pm.variables.replaceIn('{{$guid}}')")], code: 504, error: 'TEMPO_LIMITE_GATEWAY',
  }),
  pay('T19.2 Recuperar decisão na mesma tentativa', 'pedidoTimeout', 'timeoutToken', 'APROVADO', 'PAGAMENTO_APROVADO', 1, { key: vm('chaveTimeout') }),
  makeOrder('Preparar pedido para indisponibilidade', 'pedidoIndisponivel', 'indisponivelToken'),
  request('Simular indisponibilidade temporária', 'POST', `/pedidos/${vm('pedidoIndisponivel')}/pagamentos`, {
    token: 'indisponivelToken', key: vm('chaveIndisponivel'), before: [set('chaveIndisponivel', "pm.variables.replaceIn('{{$guid}}')")], code: 503, error: 'GATEWAY_INDISPONIVEL',
  }),
  pay('Recuperar após indisponibilidade', 'pedidoIndisponivel', 'indisponivelToken', 'APROVADO', 'PAGAMENTO_APROVADO', 1, { key: vm('chaveIndisponivel') }),
);

namedFolder('Multicanalidade e cancelamento',
  makeOrder('T20 Criar pedido anônimo no TOTEM', 'pedidoTotem', 'totemToken', 'TOTEM'),
  request('T13 Filtrar pedidos por canal', 'GET', '/pedidos?canalPedido=TOTEM&limit=20', { token: 'gerenteToken',
    check: [assertion('Somente TOTEM, incluindo o pedido novo', "pm.expect(data.items.every(p => p.canalPedido === 'TOTEM') && data.items.some(p => p.id === pm.collectionVariables.get('pedidoTotem') && !p.clienteId)).to.eql(true)")] }),
  cancel('Cancelar pedido anônimo no escopo da gerência', 'pedidoTotem', 'gerenteToken', 'SOLICITACAO_OPERACIONAL'),
  makeOrder('Preparar pedido WEB para cancelamento', 'pedidoCancelavel', 'clienteToken', 'WEB'),
  cancel('T22 Titular cancela antes do pagamento', 'pedidoCancelavel', 'clienteToken', 'DESISTENCIA'),
);

const loyaltyCredentials = { email: vm('fidelidadeEmail'), senha: vm('demoPassword') };
const consentPath = '/usuarios/me/consentimentos';
const reward = { beneficio: 'BENEFICIO_DEMONSTRATIVO' };
namedFolder('Privacidade e fidelização',
  request('Cadastrar cliente sintético para a demonstração', 'POST', '/usuarios', { code: 201, body: loyaltyCredentials,
    before: [set('fidelidadeEmail', "`fidelidade-${pm.variables.replaceIn('{{$guid}}')}@example.com` ")],
    check: [assertion('Conta de cliente', "pm.expect(data.perfil).to.eql('CLIENTE')")],
  }),
  request('Autenticar cliente de fidelização', 'POST', '/auth/login', { body: loyaltyCredentials, check: [set('fidelidadeToken', 'data.accessToken')] }),
  request('Consultar aviso vigente', 'GET', `${consentPath}/atual`, { token: 'fidelidadeToken',
    check: [assertion('Sem adesão prévia', "pm.expect(data.estado).to.eql('SEM_REGISTRO')"), set('versaoAviso', 'data.versaoVigente')],
  }),
  request('T26 Bloquear resgate sem adesão', 'POST', '/fidelidade/resgates', { code: 403, token: 'fidelidadeToken', key: guid, body: reward, error: 'CONSENTIMENTO_NECESSARIO' }),
  request('T23.1 Conceder consentimento', 'POST', consentPath, { code: 201, token: 'fidelidadeToken',
    body: { finalidade: 'FIDELIZACAO', versaoAviso: vm('versaoAviso'), decisao: 'CONCEDER' },
    check: [assertion('Finalidade e versão registradas', "pm.expect([data.finalidade, data.versaoAviso, data.decisao]).to.eql(['FIDELIZACAO', pm.collectionVariables.get('versaoAviso'), 'CONCEDER'])")],
  }),
  makeOrder('Criar pedido elegível a pontos', 'pedidoFidelidade', 'fidelidadeToken'),
  pay('Aprovar pagamento de pedido elegível', 'pedidoFidelidade', 'fidelidadeToken', 'APROVADO', 'PAGAMENTO_APROVADO', 1),
  request('Confirmar saldo zero antes da entrega', 'GET', '/fidelidade/saldo', { token: 'fidelidadeToken', check: [assertion('Pontos esperam a entrega', 'pm.expect(data.saldo).to.eql(0)')] }),
  transition('Iniciar preparo do pedido elegível', 'EM_PREPARO', 'cozinhaToken', 'pedidoFidelidade'),
  transition('Concluir preparo do pedido elegível', 'PRONTO', 'cozinhaToken', 'pedidoFidelidade'),
  transition('T27 Entregar pedido elegível', 'ENTREGUE', 'atendenteToken', 'pedidoFidelidade'),
  request('Consultar saldo creditado na entrega', 'GET', '/fidelidade/saldo', { token: 'fidelidadeToken',
    check: [assertion('Crédito de 12 pontos nas regras de demonstração', 'pm.expect(data.saldo).to.eql(12)')],
  }),
  request('T28 Resgatar benefício', 'POST', '/fidelidade/resgates', { code: 201, token: 'fidelidadeToken', key: vm('chaveResgate'), body: reward,
    before: [set('chaveResgate', "pm.variables.replaceIn('{{$guid}}')")],
    check: [assertion('Débito e saldo final', 'pm.expect([data.pontos, data.saldoAposResgate]).to.eql([-10, 2])'), set('idResgate', 'data.id')],
  }),
  request('T29 Repetir resgate com a mesma chave', 'POST', '/fidelidade/resgates', { code: 201, token: 'fidelidadeToken', key: vm('chaveResgate'), body: reward,
    check: [assertion('Mesmo recibo e mesmo saldo', "pm.expect([data.id,data.saldoAposResgate]).to.eql([pm.collectionVariables.get('idResgate'),2])")],
  }),
  request('T30 Bloquear novo resgate sem saldo', 'POST', '/fidelidade/resgates', { code: 409, token: 'fidelidadeToken', key: guid, body: reward, error: 'PONTOS_INSUFICIENTES' }),
  request('T31 Conferir histórico de pontos', 'GET', '/fidelidade/movimentacoes', { token: 'fidelidadeToken',
    check: [assertion('Uma entrega credita e um resgate debita', "pm.expect(data.items.map(item => item.tipo)).to.eql(['RESGATE','CREDITO'])")],
  }),
  request('T23.2 Revogar consentimento', 'POST', consentPath, { code: 201, token: 'fidelidadeToken', body: { finalidade: 'FIDELIZACAO', decisao: 'REVOGAR' },
    check: [assertion('Revogação registrada', "pm.expect([data.decisao,data.versaoAviso]).to.eql(['REVOGAR',pm.collectionVariables.get('versaoAviso')])")],
  }),
  request('T23.3 Conferir histórico de consentimentos', 'GET', consentPath, { token: 'fidelidadeToken',
    check: [assertion('Concessão e revogação em ordem', "pm.expect(data.items.map(item => item.decisao)).to.eql(['REVOGAR','CONCEDER'])")],
  }),
  request('T32 Revogação bloqueia inclusive replay de resgate', 'POST', '/fidelidade/resgates', { code: 403, token: 'fidelidadeToken', key: vm('chaveResgate'), body: reward, error: 'CONSENTIMENTO_NECESSARIO' }),
);

const period = `inicio=${vm('indicadorInicio')}&fim=${vm('indicadorFim')}`;
const indicators = `/indicadores/operacao?${period}`;
namedFolder('Indicadores operacionais',
  request('T33 Consultar operação da unidade por período e canal', 'GET', `${indicators}&canalPedido=APP`, { token: 'gerenteToken',
    before: [set('indicadorInicio', 'new Date(Date.now() - 86400000).toISOString()'), set('indicadorFim', 'new Date(Date.now() + 60000).toISOString()')],
    check: [assertion('Unidade de Recife e entregas válidas', "pm.expect([data.escopo,data.unidadeId,data.canalPedido]).to.eql(['UNIDADE',pm.collectionVariables.get('recifeId'),'APP'])"),
      assertion('Somatório por status coincide com o total de pedidos', 'pm.expect(Object.values(data.porStatus).reduce((a,b)=>a+b,0)).to.eql(data.pedidos)')],
  }),
  request('T34 Matriz consulta a rede', 'GET', `${indicators}&escopo=REDE`, { token: 'matrizToken',
    check: [assertion('Visão consolidada com vendas registradas', "pm.expect(data.escopo === 'REDE' && data.vendasConcluidas > 0 && data.pagamentos.tentativas > 0).to.eql(true)")],
  }),
  request('T35 Gerente tenta consultar a rede', 'GET', `${indicators}&escopo=REDE`, { code: 403, token: 'gerenteToken', error: 'SEM_PERMISSAO' }),
  request('T36 Gerente tenta consultar outra unidade', 'GET', `${indicators}&unidadeId=${vm('caruaruId')}`, { code: 404, token: 'gerenteToken', error: 'RECURSO_NAO_ENCONTRADO' }),
  request('T37 Consultar estoque indisponível da unidade', 'GET', '/indicadores/estoque?situacao=INDISPONIVEL', { token: 'gerenteToken',
    check: [assertion('Saldo consistente e apenas ofertas indisponíveis na página', "pm.expect(data.saldoFisico-data.reservado === data.disponivel && data.items.length > 0 && data.items.every(i=>i.situacao==='INDISPONIVEL')).to.eql(true)")],
  }),
);

const collection = {
  info: {
    name: 'Raízes do Nordeste — fluxo crítico e módulos complementares',
    description: 'Execute em sequência com o seed sintético e parâmetros padrão. Configure demoPassword localmente. A reconciliação com relógio controlado e a concorrência são verificadas no Pytest.',
    schema: 'https://schema.getpostman.com/json/collection/v2.1.0/collection.json',
  },
  variable: [{ key: 'baseUrl', value: 'http://127.0.0.1:8000' }, { key: 'demoPassword', value: '' }],
  item: folders,
};

writeFileSync(new URL('./raizes-do-nordeste.postman_collection.json', import.meta.url), JSON.stringify(collection, null, 2) + '\n');
