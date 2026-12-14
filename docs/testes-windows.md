# Guia de testes no Windows

Este guia valida o MVP com imagens de laboratório. Não uses discos físicos nem a única cópia de uma evidência.

## 1. Preparar o ambiente

Abre o PowerShell na pasta do projeto e ativa o ambiente virtual usado pela aplicação:

```powershell
.\venv\Scripts\Activate.ps1
```

Se a política de execução bloquear a ativação, não alteres a política do sistema: usa diretamente o executável do ambiente nos comandos seguintes.

Instala as dependências e confirma os módulos, usando sempre o mesmo Python:

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -c "import PySide6, pytsk3, pyewf, PIL, reportlab; print('Dependências OK')"
```

No VS Code, seleciona `venv\Scripts\python.exe` como interpretador do workspace. O projeto também pode ter um `.venv` diferente; se selecionares esse ambiente sem dependências, a aplicação pode falhar ao importar os módulos.

## 2. Testes automatizados

Executa a partir da raiz do projeto:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```

O resultado esperado é `OK` para todos os testes. A suite verifica hashes conhecidos, comparação de referência igual/diferente e sua auditoria, proveniência uniforme (versão, parâmetros e resultado), carving de JPEG/PNG/PDF (incluindo assinatura dividida entre blocos), offset e conteúdo extraído, tags EXIF de referência, PDF válido, abertura RAW sem sistema de ficheiros, mensagens de erro, persistência de casos/eventos e inicialização/estado básico da interface Qt. Testa também a imutabilidade dos registos.

### Integração opcional com NTFS, FAT32 e ext4

Foi adicionado um harness que valida reconhecimento pelo `pytsk3`, entradas esperadas em diretórios, tipo de entrada, tamanho e estado alocado/eliminado; calcula SHA-256 antes e depois para confirmar que a imagem não foi alterada. Não foram incluídas imagens binárias no repositório: usa fixtures pequenas, autorizadas e com conteúdo conhecido. Sem configurar um manifesto, o teste é marcado como ignorado, e nenhum sistema de ficheiros deve ser declarado validado só porque os testes unitários passaram.

Cria um manifesto JSON fora do repositório, por exemplo:

```json
{
	"fixtures": [
		{
			"name": "ntfs-laboratorio",
			"image": "ntfs.dd",
			"filesystem": "NTFS",
			"directories": {
				"/": [
					{"name": "amostra.txt", "directory": false, "size_bytes": 18, "deleted": false},
					{"name": "apagado.txt", "directory": false, "size_bytes": 12, "deleted": true},
					{"name": "pasta", "directory": true, "deleted": false}
				],
				"/pasta": [
					{"name": "interior.txt", "directory": false, "size_bytes": 7, "deleted": false}
				]
			}
		}
	]
}
```

Adiciona uma entrada a `fixtures` para cada imagem (o campo `filesystem` aceita `NTFS`, `FAT32` ou `EXT4`). Os caminhos de `image` são relativos à localização do manifesto. Em `directories`, declara exatamente todas as entradas esperadas por diretório; ficheiros precisam de `size_bytes`, enquanto diretórios não. Inclui entradas eliminadas apenas quando a fixture e o resultado esperado demonstram essa flag. Os tamanhos do exemplo são ilustrativos: substitui-os pelos valores reais da tua fixture.

No PowerShell, define `$env:ENA_FS_FIXTURE_MANIFEST` com o caminho absoluto para o manifesto e executa o teste específico. Se o teste falhar, verifica primeiro se o `pytsk3` desta instalação reconhece o formato e se os caminhos, tamanhos e flags do manifesto correspondem ao conteúdo conhecido. Guarda os hashes SHA-256 das fixtures e a sua origem no registo do projeto. Executa a suite completa depois da integração:

```powershell
$env:ENA_FS_FIXTURE_MANIFEST = "C:\lab\manifest.json"
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_filesystem_fixtures.py -v
```

Para executar também o teste de integração NTFS, obtém `ntfs1-gen0.E01` do conjunto NPS Test Disk Images no [Digital Corpora](https://digitalcorpora.org/corpora/disk-images/) e define a variável de ambiente antes da suite:

```powershell
$env:ENA_NTFS_IMAGE = "C:\caminho\ntfs1-gen0.E01"
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```

O teste confirma NTFS, tamanho lógico de 516554752 bytes, entradas conhecidas na raiz, metadados de `$AttrDef` e listagem do diretório vazio `/RAW`. Sem `ENA_NTFS_IMAGE`, o teste é ignorado. FAT32 e ext4 continuam por validar.

## 3. Teste manual da interface e de E01

1. Inicia a aplicação Qt: `.\venv\Scripts\python.exe .\interface.py`.
2. Cria ou seleciona um caso e indica o operador. O registo local é guardado em `dados\ena.sqlite3`.
3. Escolhe **Abrir imagem de evidência** e seleciona um conjunto E01 de laboratório. Se a imagem tiver segmentos (`.E01`, `.E02`, …), mantém todos os segmentos na mesma pasta.
4. Confirma no registo que a imagem foi aberta e que o sistema de ficheiros foi reconhecido, se suportado. A evidência e a abertura ficam registadas no caso.
5. Confirma que a lista mostra os nomes, tipos e tamanhos. Abre uma pasta com duplo clique e regressa com **Acima**.
6. Seleciona **Calcular MD5 + SHA-256** e confirma que os dois valores aparecem no registo. Compara-os com hashes calculados por uma segunda ferramenta independente, aplicada à mesma representação dos dados. Para E01, compara o conteúdo lógico exposto pela imagem, não os bytes brutos do ficheiro contentor `.E01`.
7. Seleciona **Comparar hash de referência**, escolhe MD5 ou SHA-256 e introduz o valor calculado pela ferramenta independente. Confirma a correspondência e que a auditoria guarda referência, valor calculado e resultado. Repete com um valor alterado para confirmar a divergência e verifica que os eventos incluem versão da aplicação, parâmetros e resultado.
8. Escolhe uma pasta de trabalho separada da evidência e inicia **Carving JPEG / PNG / PDF**. Regista quantos candidatos foram extraídos, os offsets e os tamanhos; confirma que os ficheiros exportados abrem quando aplicável.
9. Usa **Extrair EXIF de imagem** num JPEG de laboratório com fabricante/modelo conhecidos e, se existir, GPS de teste. Confirma os campos no registo da aplicação.
10. Seleciona **Gerar relatório PDF** e guarda-o na pasta de resultados. Confirma que inclui caminho/tamanho, hashes, listagem da raiz quando disponível, carving, EXIF e notas de limitação.
11. Fecha a aplicação e volta a abri-la antes de testar outra imagem. Confirma que o caso permanece disponível e que os eventos anteriores continuam guardados.

Uma imagem RAW de bytes aleatórios pode abrir para hashing e, ainda assim, não ter tabela de partições nem sistema de ficheiros reconhecível. Nesse caso, a mensagem de limitação é o resultado esperado; não é uma falha do hashing. O carving percorre a imagem lógica completa e não distingue ainda espaço alocado de não alocado: resultados são candidatos por assinatura, não prova de eliminação ou de recuperação completa. Cada candidato tem um limite de 128 MiB.

## 4. Registo dos resultados

Para cada execução, anota no relatório: data/hora e fuso horário, operador, Windows e arquitetura, versão de Python, versões das dependências, nome e tamanho da imagem de teste, hashes de referência, passos realizados, resultado esperado, resultado obtido, divergências e limitações. Usa imagens de teste com resultados conhecidos e guarda o relatório fora da pasta da evidência. A base é append-only ao nível da aplicação e inclui triggers SQLite contra UPDATE/DELETE; esta medida não protege contra alteração direta ou substituição do ficheiro por alguém com acesso ao disco.

## 5. Limites deste teste

Estes passos verificam a execução funcional do protótipo; não demonstram certificação ISO/IEC 17025, conformidade integral com o NIST CFTT/SWGDE, admissibilidade judicial ou proteção por bloqueador físico de escrita. A aplicação atual analisa ficheiros de imagem e não adquire discos físicos.
