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

O resultado esperado é `OK` para todos os testes. A suite verifica hashes conhecidos, comparação de referência igual/diferente e sua auditoria, proveniência uniforme (versão, parâmetros e resultado), carving de JPEG/PNG/PDF (incluindo assinatura dividida entre blocos), offset e conteúdo extraído, tags EXIF de referência, PDF válido, abertura RAW sem sistema de ficheiros, parser Registry com fixture e erros de hive/chave, associação do hive e dos resultados ao caso, auditoria de sucesso/falha, mensagens de erro, persistência de casos/eventos e inicialização/estado básico da interface Qt. Testa também a imutabilidade dos registos.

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

Para testar deteção de partições, uma fixture pode incluir também `"partition": {"start_bytes": 1048576, "size_bytes": 67108864}`. O harness exige uma única partição reconhecida com esses valores, além de validar o sistema de ficheiros e a listagem. A fixture `fat32-mbr.dd` neste workspace contém uma tabela MBR e a imagem FAT32 a partir do offset de 1 MiB.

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

O teste confirma NTFS, tamanho lógico de 516554752 bytes, entradas conhecidas na raiz, metadados de `$AttrDef` e listagem do diretório vazio `/RAW`. Sem `ENA_NTFS_IMAGE`, o teste é ignorado.

### Registo da execução neste workspace

Em 14/12/2026, a suite completa foi executada em Windows 11 Home com Python 3.13.14, `python-registry` 1.3.1, `ENA_NTFS_IMAGE=E:\ENA-lab\ntfs1-gen0.E01` e `ENA_FS_FIXTURE_MANIFEST=E:\ENA-lab\fat32-manifest.json`: **30 testes, OK, sem testes ignorados**. Passaram o teste NPS NTFS, o harness FAT32 com a fixture MBR particionada, os testes de importação externa RAW com sucesso/falha auditados e os testes do parser Registry, incluindo associação da evidência e auditoria de sucesso/falha.

| Fixture | Tamanho | SHA-256 | Resultado |
|---|---:|---|---|
| `ntfs1-gen0.E01` (NPS Test Disk Images) | 1.089.252 bytes | `96e525f53d50f986461151f8e9c07588633215477a6b8a3f744b2eeebe512460` | NTFS reconhecido; raiz e `/RAW` correspondem ao esperado |
| `fat32.dd` | 67.108.864 bytes | `72e86457175d6da7e28702b296727d7bc97d8ef77136821fe415df72819ccb5c` | FAT32 reconhecido; entradas, tamanhos e flag de eliminada correspondem ao manifesto; SHA-256 antes/depois igual |
| `fat32-mbr.dd` | 69.206.016 bytes | `1e78c13b52dfdf37055d8a27fd0af610f3c9fdae6fcf9f5038d8136f841a0795` | Uma partição FAT32 reconhecida no offset 1.048.576, tamanho 67.108.864 bytes; SHA-256 antes/depois igual |

O manifesto está em `E:\ENA-lab\fat32-manifest.json`, fora do repositório, e referencia as imagens pelos nomes relativos. Ext4 e execução de integração em Linux continuam pendentes.

### Parser Windows Registry

Executa os testes do parser independente com:

```powershell
.\venv\Scripts\python.exe -m unittest tests.test_registry_parser -v
```

O fixture `tests\fixtures\registry_issue22.hive` é o hive SYSTEM de referência do projeto `python-registry` 1.3.1, Apache-2.0. O original está em [python-registry/tests/reg_samples/issue22.hive](https://github.com/williballenthin/python-registry/tree/master/tests/reg_samples/issue22.hive); o ficheiro de licença acompanha o fixture em `tests\fixtures\python-registry-LICENSE.txt`. O tamanho é 8.192 bytes, MD5 `0f8f1276f2a4fafc03b2a31775898800` e SHA-256 `8c07023d99090b354194b319264762a3107e2e5d0614f03368de64e8ca5db11e`. Os testes validam o valor `TimeZoneKeyName`, timestamp, serialização, hive/chave inválidos e integração auditada com casos. O parser devolve a chave selecionada e os seus valores/subchaves diretos; o timestamp é preservado sem conversão de fuso horário. O parser não percorre o hive inteiro, não extrai offsets e carrega o ficheiro do hive em memória.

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

Para validar a integração Registry, cria ou seleciona um caso, escolhe **Analisar hive Registry**, seleciona um hive de laboratório e uma chave (ou deixa o campo vazio para a raiz). Confirma que o resultado é apresentado, que o hive consta como evidência e que `registry_key_parsed` aparece na auditoria. Repete com uma chave inexistente e confirma a mensagem de erro e o evento `registry_parse_failed`.

Uma imagem RAW de bytes aleatórios pode abrir para hashing e, ainda assim, não ter tabela de partições nem sistema de ficheiros reconhecível. Nesse caso, a mensagem de limitação é o resultado esperado; não é uma falha do hashing. O carving percorre a imagem lógica completa e não distingue ainda espaço alocado de não alocado: resultados são candidatos por assinatura, não prova de eliminação ou de recuperação completa. Cada candidato tem um limite de 128 MiB.

## 4. Registo dos resultados

Para cada execução, anota no relatório: data/hora e fuso horário, operador, Windows e arquitetura, versão de Python, versões das dependências, nome e tamanho da imagem de teste, hashes de referência, passos realizados, resultado esperado, resultado obtido, divergências e limitações. Usa imagens de teste com resultados conhecidos e guarda o relatório fora da pasta da evidência. A base é append-only ao nível da aplicação e inclui triggers SQLite contra UPDATE/DELETE; esta medida não protege contra alteração direta ou substituição do ficheiro por alguém com acesso ao disco.

## 5. Limites deste teste

Estes passos verificam a execução funcional do protótipo; não demonstram certificação ISO/IEC 17025, conformidade integral com o NIST CFTT/SWGDE, admissibilidade judicial ou proteção por bloqueador físico de escrita. A aplicação atual analisa ficheiros de imagem e não adquire discos físicos.
