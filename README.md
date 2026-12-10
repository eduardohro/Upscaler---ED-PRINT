# 🖼️ Upscaler — ED-PRINT

Melhorador de imagens em lote, feito para a **ED-PRINT**. Aumenta a resolução e a nitidez de fotos usando inteligência artificial (**Real-ESRGAN**), direto no computador, **sem limite de fotos** e **sem precisar de placa de vídeo**: tudo roda no processador.

Criado para substituir sites de upscale online, que limitam a quantidade de imagens e exigem envio das fotos para a internet.

---

## ✨ Funcionalidades

- **Janela própria** com a identidade da ED-PRINT (Tkinter).
- **Processamento em lote:** adicione várias fotos ou uma pasta inteira.
- **Ampliação de 2x ou 4x.**
- **Controle de suavização (0 a 1):** mistura dois modelos Real-ESRGAN.
  - menor = preserva mais textura (borra menos);
  - maior = imagem mais limpa, com menos ruído (borra mais).
- **Saída em PNG** (sem perdas) **ou JPG** (arquivo menor).
- **Pasta de saída** escolhida pelo usuário, com botão para abri-la.
- **Pula fotos já processadas**, com opção "Refazer se já existir".
- **Progresso e tempo restante** de cada foto.
- **Cancelamento** a qualquer momento.
- **Processa por blocos (tiles)**, usando pouca memória e sem emendas visíveis.
- **Corrige a rotação** de fotos de celular (EXIF).
- Erros aparecem na tela e ficam salvos em `erro.log`.

## 💻 Requisitos

- Windows
- [Python 3 (64 bits)](https://www.python.org/downloads/) com as opções **"Add python.exe to PATH"** e **"tcl/tk and IDLE"** marcadas
- Internet apenas na instalação (cerca de 300 MB)

## 📦 Instalação

1. Baixe ou clone este repositório em um lugar fixo (ex.: `C:\Upscaler`):
   ```bash
   git clone https://github.com/eduardohro/Upscaler---ED-PRINT.git
   ```
2. Dê dois cliques em **`instalar.bat`** (só na primeira vez).
   Ele cria o ambiente virtual, instala o PyTorch (versão CPU) e as dependências e baixa os modelos.

## 🚀 Como usar

1. Dê dois cliques em **`abrir.bat`**.
   Dica: botão direito em `abrir.bat` > **Enviar para** > **Área de trabalho** para criar um atalho.
2. Adicione as fotos ou uma pasta.
3. Ajuste a suavização, a ampliação e o formato.
4. Clique em **MELHORAR IMAGENS**.
5. Use **Abrir pasta** para ver as fotos prontas.

### Modo sem janela (linha de comando)

Coloque as fotos na pasta `entrada` e rode:

```bash
venv\Scripts\python.exe melhorar.py
```

As imagens prontas vão para a pasta `saida`.

## 🎛️ Dicas de ajuste

| Situação | Suavização |
|---|---|
| Foto saindo borrada ("passada de pincel") | 0 a 0.2 |
| Uso geral | 0.3 (padrão) |
| Foto com muito ruído / granulado | 0.5 a 0.7 |

> Sem placa de vídeo, cada foto pode levar alguns minutos. Dá para deixar rodando e fazer outra coisa.

## 🛠️ Tecnologias

- Python + Tkinter (interface)
- [PyTorch](https://pytorch.org/) (CPU)
- [Spandrel](https://github.com/chaiNNer-org/spandrel) (carregamento dos modelos)
- [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) — modelos `realesr-general-x4v3` e `realesr-general-wdn-x4v3`
- Pillow e NumPy

## 📁 Estrutura

```
Upscaler---ED-PRINT/
├── app.py          # janela do programa
├── melhorar.py     # motor de upscale (também roda pelo terminal)
├── instalar.bat    # instalação (primeira vez)
├── abrir.bat       # abre o programa
├── LEIA-ME.txt     # instruções rápidas
├── logo.png
├── icone.ico
├── entrada/        # fotos para o modo terminal
└── modelos/        # modelos Real-ESRGAN (.pth)
```

## 📜 Créditos

Os modelos de IA são do projeto [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN), de Xintao Wang, sob licença BSD-3-Clause.

## 👤 Autor

**Eduardo** — Engenheiro de Software · [@eduardohro](https://github.com/eduardohro)

Desenvolvido para uso na **ED-PRINT**.
