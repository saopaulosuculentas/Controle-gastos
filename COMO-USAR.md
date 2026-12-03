# Como usar o controle de gastos

A apresentação fica na página inicial deste repositório ([README.md](README.md)).

## Lançar um gasto

Mande no chat do Claude, em texto livre. Ex.: *"Luan, hoje, R$ 1.330 no Pix, 1 caixa de mini aspirador"*.
O Claude registra o gasto, atualiza a apresentação e publica no `main`.

## O que pode ser editado à mão

- **Anotações:** a seção no final do `README.md` é livre. Edite pelo GitHub (ícone de lápis). O texto continua lá nas próximas atualizações.
- **Números e lançamentos:** são gerados pelo Claude. Para corrigir algum, é só pedir no chat.

## Bastidores (não precisa mexer)

- `gastos.csv` guarda os lançamentos: data, pessoa, categoria, descrição, valor, forma de pagamento, comprovante e observação.
- `config.json` guarda as pessoas, as cores, as categorias e as formas de pagamento.
- `gerar.py` confere os dados e gera o `README.md` e os slides da pasta `slides/`. Para rodar à mão: `python3 gerar.py` (Python 3.9 ou mais novo, sem bibliotecas extras).

## Página fora do GitHub

O `gerar.py` também gera o `index.html` (a partir do modelo `lp_modelo.html`), uma página no estilo landing page com os mesmos dados. Ela fica no ar pelo GitHub Pages: https://saopaulosuculentas.github.io/Controle-gastos/
