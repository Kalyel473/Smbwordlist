
# SmbWordlists

Ferramenta em Python para geração de wordlists de usuários e senhas voltadas a testes de autenticação no protocolo SMB/Samba (porta 445), incluindo enumeração via NetBIOS/Workgroup. O projeto foi criado para apoio em laboratórios próprios, CTFs e auditorias de segurança com autorização formal do responsável pelo ambiente.

A ferramenta combina um motor de mutação de palavras (variações de maiúsculas/minúsculas, leet speak, prefixos e sufixos numéricos/símbolos, padrões sazonais e sequências de teclado) com geração de nomes de usuário baseados em padrões reais de contas Windows/Samba, e conta ainda com um módulo opcional de enriquecimento por modelo de linguagem (LLM), usado para sugerir palavras-chave a partir de informações coletadas via OSINT sobre o alvo.

## Aviso legal

Esta ferramenta deve ser utilizada exclusivamente em ambientes nos quais você possui autorização explícita e formal para realizar testes de segurança: laboratórios próprios, ambientes de CTF ou contratos de pentest/auditoria devidamente assinados. O uso contra sistemas de terceiros sem autorização é crime previsto em lei. Os autores e colaboradores deste repositório não se responsabilizam pelo uso indevido da ferramenta.

## Sumário

- [Visão geral](#visão-geral)
- [Funcionalidades](#funcionalidades)
- [Requisitos](#requisitos)
- [Instalação](#instalação)
- [Uso básico](#uso-básico)
- [Opções de linha de comando](#opções-de-linha-de-comando)
- [Módulo opcional de IA (LLM)](#módulo-opcional-de-ia-llm)
- [Arquivos de saída](#arquivos-de-saída)
- [Exemplos de uso completo](#exemplos-de-uso-completo)
- [Integração com outras ferramentas](#integração-com-outras-ferramentas)
- [Estrutura do projeto](#estrutura-do-projeto)
- [Perguntas frequentes](#perguntas-frequentes)
- [Contribuindo](#contribuindo)
- [Licença](#licença)

## Visão geral

Em um teste de segurança contra um serviço SMB, a qualidade da wordlist é o que mais influencia a taxa de sucesso de um ataque de força bruta ou de dicionário. Listas genéricas, baixadas prontas da internet, costumam ser grandes, lentas de testar e pouco direcionadas ao alvo real. O SmbWordlists resolve esse problema gerando listas sob medida, a partir de informações que o profissional já levantou durante a fase de reconhecimento: nome da empresa, nomes de funcionários, workgroup, hostname da máquina alvo e, opcionalmente, qualquer outro dado coletado via OSINT.

O resultado são listas menores, mais rápidas de testar e com maior probabilidade de conter a credencial real, em vez de depender apenas de volume.

## Funcionalidades

- Geração de lista de usuários prováveis, incluindo contas padrão de sistemas Windows/Samba (administrator, admin, guest, root, entre outras) e variações baseadas em nomes reais informados pelo usuário (padrão nome.sobrenome, primeira letra mais sobrenome, etc.).
- Geração de lista de senhas por mutação de palavras-base: variações de caixa (maiúscula/minúscula/capitalizada), leet speak (a para 4, e para 3, i para 1, o para 0, s para 5, t para 7), prefixos e sufixos comuns (anos, números sequenciais, símbolos).
- Palavras sazonais (meses e estações do ano), frequentes em políticas de senha que exigem troca periódica.
- Sequências de teclado comuns (qwerty123, asdf1234, entre outras), usadas como senha de fácil memorização.
- Geração de variações a partir do nome da empresa, do workgroup/NetBIOS e do hostname do alvo.
- Combinação com uma wordlist externa própria, informada pelo usuário, somada ao processo de mutação.
- Filtro de política de complexidade (letra maiúscula, letra minúscula, dígito, caractere especial), incluindo um atalho que já aplica a política padrão do Active Directory.
- Geração opcional de lista de nomes de compartilhamento (shares) SMB comuns, útil para enumeração.
- Geração opcional de candidatos de nome de workgroup/NetBIOS, úteis para orientar ferramentas de descoberta de rede.
- Geração opcional de uma lista de credenciais padrão de fábrica, documentadas publicamente, para checklist de dispositivos com SMB embarcado (NAS, impressoras, roteadores) que não tiveram a senha padrão alterada.
- Geração opcional de uma lista combinada no formato usuario:senha, compatível com ferramentas como Hydra e CrackMapExec.
- Módulo opcional de enriquecimento por IA (LLM), que sugere palavras-chave adicionais a partir de um contexto textual informado pelo usuário, suportando um modelo local via Ollama ou qualquer API compatível com o padrão OpenAI.
- Ferramenta escrita inteiramente em Python, usando apenas bibliotecas padrão da linguagem, sem necessidade de instalar dependências externas para o funcionamento básico.

## Requisitos

- Python 3.8 ou superior.
- Nenhuma dependência externa é necessária para o funcionamento padrão da ferramenta, pois ela utiliza apenas módulos da biblioteca padrão do Python.
- Para o módulo opcional de IA, é necessário ter acesso a um dos seguintes:
  - Uma instância local do Ollama, com um modelo já baixado, ou
  - Uma chave de API válida para um serviço compatível com o formato de API da OpenAI.
- Sistema operacional Linux, macOS ou Windows (com Python instalado e configurado no PATH).

## Instalação

Clone o repositório:

```
git clone https://github.com/Kalyel473/SmbWordlists.git
cd SmbWordlists
```

Verifique se o Python 3 está instalado corretamente:

```
python3 --version
```

Como a ferramenta não possui dependências externas obrigatórias, nenhuma instalação adicional é necessária. Basta executar o script diretamente com o Python:

```
python3 Smbwordlists.py --help
```

Caso o comando acima exiba a lista de opções da ferramenta, a instalação está concluída e funcional.

### Instalação opcional para o módulo de IA

Se você pretende utilizar o módulo opcional de enriquecimento por IA com um modelo local, é necessário instalar o Ollama separadamente, seguindo a documentação oficial do projeto, e baixar um modelo de sua preferência, por exemplo:

```
ollama pull llama3
```

Nenhuma instalação adicional é necessária caso você opte por utilizar uma API compatível com o padrão OpenAI, bastando possuir uma chave de API válida.

## Uso básico

A execução mais simples da ferramenta gera uma lista de usuários e uma lista de senhas com os valores padrão, sem nenhuma informação específica sobre o alvo:

```
python3 Smbwordlists.py
```

Por padrão, os arquivos são salvos no diretório `smb_wordlists`, criado automaticamente na pasta atual, contendo:

- `usuarios_smb.txt`
- `senhas_smb.txt`

Para direcionar a geração a um alvo específico, informe ao menos o nome da empresa:

```
python3 Smbwordlists.py -c "NomeDaEmpresa"
```

Para incluir nomes de pessoas conhecidas do ambiente (funcionários, administradores de rede, etc.):

```
python3 Smbwordlists.py -c "NomeDaEmpresa" -n "joao.silva,maria.souza"
```

## Opções de linha de comando

### Dados do alvo

| Opção | Descrição |
|---|---|
| `-c`, `--company` | Nome da empresa ou do alvo, usado para gerar variações de usuário e senha. |
| `-n`, `--names` | Lista de nomes separados por vírgula, usada para gerar usuários e variações de senha. |
| `-g`, `--workgroup` | Workgroup ou nome NetBIOS do ambiente alvo (exemplo: WORKGROUP, EMPRESA-SRV). |
| `-H`, `--hostname` | Hostname ou nome NetBIOS da máquina alvo. |
| `-w`, `--wordlist` | Caminho para um arquivo de palavras próprio, uma por linha, a ser combinado no processo de mutação de senhas. |

### Controle da mutação de senhas

| Opção | Descrição |
|---|---|
| `--no-leet` | Desativa as substituições em estilo leet speak. |
| `--no-case` | Desativa as variações de maiúsculas e minúsculas. |
| `--no-seasonal` | Desativa as palavras sazonais (meses e estações do ano). |
| `--no-keyboard` | Desativa as sequências de teclado. |
| `--min-len` | Tamanho mínimo das senhas geradas. Padrão: 4. |
| `--max-len` | Tamanho máximo das senhas geradas. Padrão: 20. |
| `--max-entries` | Número máximo de senhas na lista final. Use 0 para não aplicar limite. Padrão: 50000. |

### Política de complexidade

| Opção | Descrição |
|---|---|
| `--require-upper` | Mantém apenas senhas com ao menos uma letra maiúscula. |
| `--require-lower` | Mantém apenas senhas com ao menos uma letra minúscula. |
| `--require-digit` | Mantém apenas senhas com ao menos um dígito. |
| `--require-special` | Mantém apenas senhas com ao menos um caractere especial. |
| `--policy-ad` | Atalho que aplica a política padrão do Active Directory (maiúscula, minúscula e dígito obrigatórios, tamanho mínimo de 8 caracteres). |

### Artefatos adicionais

| Opção | Descrição |
|---|---|
| `--gen-shares` | Gera também um arquivo com nomes de compartilhamento SMB comuns. |
| `--gen-netbios` | Gera também um arquivo com candidatos de nome de workgroup/NetBIOS. |
| `--gen-vendor-defaults` | Gera também um arquivo com credenciais padrão de fábrica conhecidas publicamente. |
| `--gen-combo` | Gera também um arquivo combinado no formato usuario:senha. |
| `--combo-max-pairs` | Número máximo de pares usuario:senha no arquivo combinado. Padrão: 20000. |

### Módulo de IA (opcional)

| Opção | Descrição |
|---|---|
| `--llm-enable` | Ativa o uso opcional de um modelo de IA para sugerir palavras-chave. |
| `--llm-provider` | Provedor do modelo: `ollama` (padrão, local) ou `openai-compatible`. |
| `--llm-model` | Nome do modelo a ser utilizado no provedor escolhido. |
| `--llm-base-url` | URL base da API do provedor de IA. |
| `--llm-api-key` | Chave de API do provedor, também pode ser definida pela variável de ambiente `LLM_API_KEY`. |
| `--llm-context` | Texto livre com informações sobre o alvo, coletadas via OSINT, para orientar as sugestões do modelo. |
| `--llm-context-file` | Arquivo de texto contendo as informações sobre o alvo, alternativa a `--llm-context`. |
| `--llm-num-words` | Número máximo de palavras-chave que o modelo deve sugerir. Padrão: 40. |

### Saída

| Opção | Descrição |
|---|---|
| `-o`, `--output-dir` | Diretório onde os arquivos gerados serão salvos. Padrão: `smb_wordlists`. |
| `--users-filename` | Nome do arquivo de usuários gerado. Padrão: `usuarios_smb.txt`. |
| `--passwords-filename` | Nome do arquivo de senhas gerado. Padrão: `senhas_smb.txt`. |

Para visualizar todas as opções diretamente no terminal, a qualquer momento:

```
python3 Smbwordlists.py --help
```

## Módulo opcional de IA (LLM)

O módulo de IA é completamente opcional e só é executado quando a flag `--llm-enable` é informada junto de algum contexto. Sem essa flag, a ferramenta funciona de forma idêntica à descrita nas seções anteriores, sem qualquer tentativa de conexão externa.

Quando ativado, o usuário fornece um texto livre com informações já coletadas sobre o alvo durante a fase de reconhecimento (nomes de funcionários, nomes de projetos internos, datas relevantes, siglas, jargões da empresa). Esse texto é enviado ao modelo de linguagem configurado, que responde com uma lista de palavras-chave plausíveis. Essas palavras são então incorporadas ao mesmo processo de mutação já utilizado para as demais listas, gerando usuários e senhas adicionais mais aderentes ao contexto real do alvo.

Caso o serviço de IA esteja indisponível, a chave de API esteja incorreta ou ocorra qualquer falha de rede, a ferramenta registra um aviso e continua normalmente a geração das listas, sem interromper a execução.

### Usando um modelo local via Ollama

```
python3 Smbwordlists.py -c "NomeDaEmpresa" \
  --llm-enable \
  --llm-provider ollama \
  --llm-model llama3 \
  --llm-context "Empresa NomeDaEmpresa, projeto interno Aurora, fundador Carlos Mendes, fundada em 2019"
```

### Usando uma API compatível com OpenAI

```
export LLM_API_KEY="sua_chave_aqui"

python3 Smbwordlists.py -c "NomeDaEmpresa" \
  --llm-enable \
  --llm-provider openai-compatible \
  --llm-model gpt-4o-mini \
  --llm-context-file osint_notas.txt
```

## Arquivos de saída

Dependendo das opções utilizadas, a ferramenta pode gerar os seguintes arquivos dentro do diretório de saída:

| Arquivo | Gerado quando | Conteúdo |
|---|---|---|
| `usuarios_smb.txt` | Sempre | Lista de nomes de usuário prováveis. |
| `senhas_smb.txt` | Sempre | Lista de senhas geradas por mutação. |
| `shares_smb.txt` | `--gen-shares` | Nomes de compartilhamento SMB comuns. |
| `netbios_candidatos.txt` | `--gen-netbios` | Candidatos de nome de workgroup/NetBIOS. |
| `defaults_fabricante.txt` | `--gen-vendor-defaults` | Pares usuario:senha de credenciais padrão de fábrica. |
| `combo_user_pass.txt` | `--gen-combo` | Pares usuario:senha combinados, prontos para uso em ferramentas de autenticação. |

## Exemplos de uso completo

Geração simples, apenas com o nome da empresa:

```
python3 Smbwordlists.py -c "EmpresaExemplo"
```

Geração completa, com nomes de funcionários, workgroup, hostname e todos os artefatos adicionais:

```
python3 Smbwordlists.py \
  -c "EmpresaExemplo" \
  -n "joao.silva,maria.souza,carlos.mendes" \
  -g "EMPRESA-SRV" \
  -H "FILESERVER01" \
  --policy-ad \
  --gen-shares \
  --gen-netbios \
  --gen-vendor-defaults \
  --gen-combo \
  -o resultados_empresa_exemplo
```

Geração aplicando uma wordlist própria e exigindo senhas com complexidade específica:

```
python3 Smbwordlists.py \
  -c "EmpresaExemplo" \
  -w minha_wordlist_customizada.txt \
  --require-upper --require-digit \
  --min-len 6 --max-len 14
```

## Integração com outras ferramentas

Os arquivos gerados pela ferramenta seguem formatos compatíveis com utilitários amplamente usados em testes de segurança sobre SMB, permitindo uso direto em um fluxo de trabalho de auditoria:

Descoberta do workgroup e do nome NetBIOS real do alvo:

```
nmblookup -A <alvo>
```

Enumeração de compartilhamentos com um usuário da lista gerada:

```
smbclient -L //<alvo>/ -U <usuario_da_lista>
```

Teste de autenticação com CrackMapExec, utilizando as listas de usuários e senhas:

```
crackmapexec smb <alvo> -u usuarios_smb.txt -p senhas_smb.txt
```

Teste de autenticação com Hydra, utilizando a lista combinada usuario:senha:

```
hydra -C combo_user_pass.txt smb://<alvo>
```

Todos os exemplos acima pressupõem um ambiente de teste autorizado, de laboratório próprio ou de auditoria contratada formalmente.

## Estrutura do projeto

```
SmbWordlists/
├── Smbwordlists.py    Script principal da ferramenta
└── README.md               Este documento
```

## Perguntas frequentes

**A ferramenta precisa de conexão com a internet para funcionar?**
Não. O funcionamento padrão da ferramenta é inteiramente local e não realiza nenhuma chamada de rede. A única exceção é o módulo opcional de IA, que só se conecta à internet (ou a um serviço local, no caso do Ollama) quando explicitamente ativado pela flag `--llm-enable`.

**É necessário instalar bibliotecas externas?**
Não, para o uso padrão da ferramenta. Todo o código utiliza apenas módulos da biblioteca padrão do Python. Dependências externas só são necessárias caso se opte por utilizar o módulo opcional de IA com um provedor específico.

**A ferramenta realiza algum tipo de ataque ou conexão com o alvo?**
Não. A ferramenta apenas gera arquivos de texto contendo listas de usuários e senhas. Nenhuma conexão, autenticação ou ataque é realizado pelo script. A etapa de teste efetivo contra o alvo deve ser feita por outras ferramentas especializadas, como as citadas na seção de integração, sempre em ambiente autorizado.

**Posso usar a ferramenta contra qualquer servidor SMB que eu encontrar?**
Não. O uso da ferramenta é restrito a ambientes nos quais você possui autorização explícita e formal. Consulte o aviso legal no início deste documento.

## Contribuindo

Sugestões, correções e melhorias são bem-vindas por meio de issues e pull requests neste repositório. Ao propor uma nova funcionalidade, descreva claramente o caso de uso educacional ou de auditoria autorizada ao qual ela se destina.

## Licença

Este projeto é disponibilizado para fins educacionais e de apoio a testes de segurança autorizados. Consulte o arquivo de licença do repositório, quando presente, para os termos completos de uso e distribuição.