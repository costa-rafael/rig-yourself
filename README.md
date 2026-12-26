# PC Gamer: caçador de preços e montagem

App local para macOS que pesquisa peças de PC gamer em lojas portuguesas e em sites de usados, mostra as
oportunidades mais baratas e deixa guardar as peças numa **Montagem**, com verificação de compatibilidade e
montagem automática por orçamento.

Lojas: PCDiga, Globaldata, PcComponentes, Worten, Chip7, OLX e CustoJusto.

## Requisitos

- macOS
- Python 3 (testado com Python 3.15)
- Ligação à internet

## Instalação

1. Clona o repositório e entra na pasta:

   ```bash
   git clone <url-do-repo>
   cd pc-gamer
   ```

2. Cria o ambiente Python e instala as dependências:

   ```bash
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```

   O `run.sh` faz este passo sozinho na primeira vez, por isso este passo é opcional.

3. Arranca a app:

   ```bash
   ./run.sh
   ```

   Abre http://localhost:8765 no browser. Na primeira vez, vai a **Definições → Atualizar preços agora**
   para fazer a primeira recolha. Demora alguns minutos.

## Recolha diária automática (09:00)

```bash
./install_daily.sh
```

Isto instala um agente do `launchd` que recolhe os preços todos os dias às 09:00. Se o Mac estiver
desligado a essa hora, corre assim que acordar.

- Mudar a hora: `PCB_HOUR=20 ./install_daily.sh`
- Testar já: `launchctl kickstart gui/$(id -u)/pt.pcgamer.collector`
- Remover: `./install_daily.sh --uninstall`
- Log: `data/collector.log`

Cada recolha envia uma notificação do macOS e, se configurado, um email.

**Atenção:** o agente guarda o caminho da pasta onde o `install_daily.sh` foi corrido. Se mudares a pasta
do projeto, volta a correr o `install_daily.sh`.

## Email diário (opcional)

1. Copia `.env.example` para `.env`.
2. Preenche `PCB_EMAIL_TO`, `PCB_SMTP_USER` e `PCB_SMTP_PASS`.
3. Em `PCB_SMTP_PASS` usa uma **palavra-passe de app** do Google, não a palavra-passe normal.
   Cria-a em https://myaccount.google.com/apppasswords (precisa da verificação em 2 passos ativa).

O ficheiro `.env` fica fora do git.

## Testes

```bash
.venv/bin/pip install pytest
.venv/bin/python -m pytest tests
```

## O que é uma "oportunidade"

- O preço desceu 5% ou mais em relação ao mínimo dos últimos 30 dias, nessa loja ou anúncio.
- Está 12% ou mais abaixo da mediana das lojas para o mesmo modelo.
- Usado com 30% ou mais de desconto face ao preço novo. Mais de 65% abaixo fica marcado como **suspeito**.
- Promoção da loja de 15% ou mais face ao preço riscado.

As pesquisas e os limites de preço estão em `searches.json`. Também os podes editar na app, em Definições.

## Estrutura

- `pcbuilder/scrapers/`: um ficheiro por loja
- `pcbuilder/compat.py` e `specs_db.py`: leitura de especificações a partir dos títulos e regras de compatibilidade
- `pcbuilder/autobuild.py`: montagem automática por orçamento (qualidade/preço ou máximo desempenho)
- `pcbuilder/collector.py`: recolha e deteção de oportunidades
- `pcbuilder/notify.py`: notificação do macOS e email
- `pcbuilder/app.py` e `static/`: interface web
- `data/pcbuilder.db`: histórico de preços e a tua montagem (SQLite, criada automaticamente, fora do git)

## Notas

- Os sites podem mudar a estrutura das páginas. Se uma loja deixar de aparecer, o scraper dessa loja
  precisa de ajuste.
- A PcComponentes está atrás de uma proteção anti-bot, por isso a recolha faz uma pausa maior entre pedidos.
- O desempenho das placas gráficas e processadores usado na montagem automática vem de uma tabela
  aproximada (`pcbuilder/autobuild.py`), não de um benchmark oficial.
