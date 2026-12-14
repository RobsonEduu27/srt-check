# SRT Check

Confira as legendas antes de importar um arquivo no editor de vídeo. A ferramenta mostra o arquivo e a linha de cada problema. Ela roda localmente em Python 3.10 ou superior, sem enviar as legendas para um servidor.

[Baixar a versão 1.0.0](https://github.com/RobsonEduu27/srt-check/releases/tag/v1.0.0) · [English](README.md) · [Relatar um problema](https://github.com/RobsonEduu27/srt-check/issues/new/choose)

## Usar com o mouse

1. Instale o Python 3.10 ou superior com Tk, incluído no instalador padrão para Windows.
2. Baixe [SRT-Check.pyzw](https://github.com/RobsonEduu27/srt-check/releases/download/v1.0.0/SRT-Check.pyzw). Abra com dois cliques ou rode `python SRT-Check.pyzw`.
3. Selecione **PT-BR** se a tela estiver em inglês. Escolha **Abrir arquivos** ou **Verificar pasta**. A busca inclui as subpastas.
4. Selecione uma linha para ver o caminho completo. Confira os avisos de sobreposição no áudio, já que dois personagens podem falar ao mesmo tempo.

Para usar com CapCut, Premiere Pro ou DaVinci Resolve, confira o arquivo SRT salvo no computador e importe a versão revisada pelo menu de legendas do seu editor. O SRT Check trabalha com arquivos e mantém o projeto de edição intacto.

## Instalar pelo terminal

```sh
python -m pip install https://github.com/RobsonEduu27/srt-check/releases/download/v1.0.0/srt_check_local-1.0.0-py3-none-any.whl
srt-check-local "meu video.srt"
srt-check-local --recursive --json ./legendas > relatorio.json
```

Use o link acima. O nome `srt-check` no PyPI corresponde a outro projeto. Para experimentar sem instalar, extraia o [código-fonte](https://github.com/RobsonEduu27/srt-check/archive/refs/tags/v1.0.0.zip) e execute `python srt_check.py examples/sample.srt`. O exemplo `examples/zero.srt` contém um erro intencional na linha 2.

## O que a ferramenta confere

- Números repetidos ou inválidos, blocos sem texto e possíveis separadores ausentes.
- Horários fora de ordem, inválidos, invertidos ou com duração zero.
- Sobreposições, tratadas como avisos. Use `--strict` para que também interrompam uma automação.
- Arquivos UTF-8 com ou sem BOM e UTF-16 com BOM. Os relatórios incluem caminhos e números de linha. Remova caminhos pessoais antes de compartilhar.

O comando retorna `0` se passou, `1` se houve falha na validação ou `2` se os argumentos foram inválidos.

## Corrigir duração zero

A verificação normal apenas lê os arquivos. Feche o editor e trabalhe em uma cópia. Selecione **Corrigir arquivo selecionado** e confirme ou execute `srt-check-local --fix-zero "meu video.srt"`.

O fim da legenda passa para o começo do próximo bloco ou para um segundo após o início atual, o que vier primeiro. Se houver outro problema, conflito de horário, falta de espaço ou duração zero no último bloco, a ferramenta preserva todo o arquivo.

A ferramenta testa o resultado e cria uma cópia com a extensão `.srt.bak` antes de substituir o arquivo. Se já existir um backup, a operação para. Confira o resultado com o áudio. Para desfazer, guarde a versão corrigida em separado e restaure o arquivo original a partir do backup.

[Contribuir](CONTRIBUTING.md) · [Histórico](CHANGELOG.md) · [Licença MIT](LICENSE)
