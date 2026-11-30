# Instituto Ceane Baggio (Dra. Ceane), Chapecó/SC

Material salvo para reutilizar no relatório desta cliente. Primeiro contato com a cliente: ainda **não fazemos o tráfego dela**. O relatório é um **diagnóstico inicial do comercial**, não uma avaliação de campanha.

## Quem é a cliente
- Estética facial e harmonização, Dra. Ceane. Endereço: R. Independência, 325D, Jardim Itália, Chapecó/SC.
- Número comercial analisado: +55 49 9999-5877 (WhatsApp Business, perfil "Instituto Ceane Baggio").
- Atendimento feito por uma atendente da equipe (assina como "Cadu"), pelo WhatsApp Web. Há outra profissional atendendo (Dra. Emanueli) e consultas online.
- Sistema de agendamento e pré-consulta: Clinicorp (questionário enviado ao paciente depois do pagamento da taxa).

## Como os dados foram obtidos
- Servidor Uazapi: `https://dramariana.uazapi.com`. O token da instância **não está salvo no repositório**; peça ao responsável.
- Extração: `python3 whatsapp/extrair_uazapi.py --dias 30` com `UAZAPI_URL`, `UAZAPI_TOKEN` e `SAIDA=whatsapp/dados-ceane`.
- A instância foi criada em 30/11/2026. O histórico só chegou de **23/11 às 11h50 a 30/11 às 11h58** (7 dias). Antes disso, apenas registros de ligação.
- Duas conversas (uma individual e um grupo) vieram truncadas em 400 mensagens, limite da API.
- Conversas completas (com nomes, telefones e dados de pacientes) ficam em `whatsapp/dados-ceane/`, ignorada pelo git. **Não commitar.**

## O que está salvo aqui
| Arquivo | Conteúdo |
|---|---|
| `metricas.json` | Métricas calculadas por `whatsapp/ceane_metricas.py` (leads, velocidade, funil, roteiro, momento do agendamento, leads maduros) |
| `eventos_anonimizados.csv` | 1 linha por mensagem: conversa (hash), horário, quem enviou, tipo, etapa do roteiro, anúncio. Sem texto, nomes nem telefones |
| `roteiro_textos_padrao.md` | Textos padrão da clínica (idênticos em 3 ou mais conversas) |

## Roteiro de atendimento (identificado nas conversas)
1. Anúncio ou contato: mensagem pronta "Olá! Que bom ter você aqui. Vamos seguir com o seu atendimento?".
2. Boas-vindas com o nome do perfil, apresentação da atendente.
3. Pergunta "o que mais te incomoda no seu rosto?".
4. Empatia sobre a queixa + "já realizou algum procedimento ou é a primeira vez?".
5. Cidade (Chapecó ou outra; avaliação presencial ou online).
6. "Podemos iniciar dessa forma?".
7. Oferta de horário.
8. Consulta de R$ 300 com taxa de agendamento antecipada de R$ 150 (Pix ou cartão); resto no dia.
9. Comprovante, depois questionário no Clinicorp.
10. Confirmação de véspera (chegar 10 min antes, tolerância de 10 min, cancelar com 24 h) e endereço.
11. Follow-up de reativação para quem some, e acompanhamento pós-procedimento.

## Definições usadas nas métricas
- **Lead novo**: conversa que recebeu as boas-vindas ou que traz a marca de anúncio do WhatsApp. Fornecedores excluídos.
- **Expediente**: segunda a sexta 9h–20h, sábado 9h–15h (observado nos envios da equipe). Domingo não há envios.
- **Taxa paga**: lead enviou comprovante (imagem ou documento) depois da mensagem da taxa, ou a clínica enviou o questionário pré-consulta. Aproximação; pagamentos por ligação ou presencial não aparecem.
- **Lead maduro**: chegou há mais de 48 h do fim da janela.

## Números principais (23/11 a 30/11/2026)
- 294 conversas individuais, 69 leads novos (39 com marca de anúncio, 30 sem).
- Funil: 69 → 44 respondem à 1ª pergunta → 22 recebem horário → 18 recebem valor e taxa → 5 taxas pagas (7%). Só leads maduros (47): 32 → 18 → 15 → 3.
- 1ª resposta: mediana 4,7 min no expediente; 12,5 h fora (29 leads, 42%).
- 17 leads perguntaram o valor e 11 não o receberam.
- Confirmação de véspera: 42 enviadas, 37 confirmaram.
- Follow-up: cerca de metade responde.

## Decisões e pendências
- Relatório publicado no formato diagnóstico (acertos, erros, roteiro, timing, funil). Sem comparação com outro período, porque não há histórico anterior.
- Sem dados de anúncio: a conta de anúncios da Dra. Ceane não está conectada. Os anúncios com marca no WhatsApp vêm de campanhas anteriores à nossa entrada.
- Pendente: exportar o mês anterior (conversas ou Clinicorp) para completar 30 dias.
