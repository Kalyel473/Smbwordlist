import argparse
import itertools
import json
import os
import re
import string
import sys
import urllib.error
import urllib.request
from datetime import datetime


LEET_MAP = {
    "a": ["a", "4", "@"],
    "e": ["e", "3"],
    "i": ["i", "1", "!"],
    "o": ["o", "0"],
    "s": ["s", "5", "$"],
    "t": ["t", "7"],
}

DEFAULT_SMB_USERS = [
    "administrator",
    "admin",
    "guest",
    "root",
    "smbuser",
    "backup",
    "sysadmin",
    "support",
    "user",
    "test",
    "samba",
    "pdc",
    "operator",
    "nobody",
    "ftp",
    "www-data",
    "pi",
    "print",
    "scanner",
    "nas",
    "svc_backup",
    "svc_smb",
    "service",
    "helpdesk",
    "ti",
    "financeiro",
    "rh",
]

# Credenciais padrao de fabrica documentadas publicamente por fabricantes
# de NAS/roteadores/impressoras que expoem servico SMB (porta 445).
# Uso exclusivo para checklist de "defaults nao alterados" em auditorias
# autorizadas (ex.: dispositivos esquecidos na rede do cliente).
VENDOR_DEFAULT_CREDS = [
    ("admin", "admin"),
    ("admin", "password"),
    ("admin", ""),
    ("admin", "1234"),
    ("admin", "admin123"),
    ("administrator", "admin"),
    ("root", "root"),
    ("root", "admin"),
    ("guest", ""),
    ("guest", "guest"),
    ("nasadmin", "nasadmin"),
    ("supervisor", "supervisor"),
]

COMMON_BASE_WORDS = [
    "password",
    "senha",
    "admin",
    "administrador",
    "workgroup",
    "samba",
    "smb",
    "windows",
    "server",
    "servidor",
    "empresa",
    "office",
    "escritorio",
    "backup",
    "welcome",
    "bemvindo",
    "changeme",
    "trocar",
    "default",
    "padrao",
    "123456",
    "qwerty",
    "letmein",
]

# Nomes de mes/estacao usados com frequencia em politicas de senha
# "troque a senha todo mes" (muito comuns em redes corporativas BR).
SEASONAL_WORDS = [
    "janeiro",
    "fevereiro",
    "marco",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
    "verao",
    "outono",
    "inverno",
    "primavera",
]

# Sequencias de teclado comuns (keyboard walks), muito usadas como senha
# "facil de lembrar" em contas de servico/administrativas.
KEYBOARD_WALKS = [
    "qwerty",
    "qwerty123",
    "asdf1234",
    "zxcvbnm",
    "1qaz2wsx",
    "qazwsx",
    "1q2w3e4r",
    "qwertyuiop",
    "asdfghjkl",
    "0987654321",
    "123qwe",
]

# Nomes de compartilhamento (shares) SMB mais comuns, uteis para
# enumeracao com smbclient -L / smbmap, nao sao senhas.
COMMON_SMB_SHARES = [
    "ADMIN$",
    "C$",
    "D$",
    "IPC$",
    "print$",
    "backup",
    "public",
    "publico",
    "share",
    "shared",
    "compartilhado",
    "dados",
    "data",
    "docs",
    "documentos",
    "financeiro",
    "rh",
    "ti",
    "scans",
    "digitalizacoes",
    "home",
    "users",
    "usuarios",
    "nas",
    "backup_server",
]

COMMON_SUFFIXES = [
    "",
    "1",
    "12",
    "123",
    "1234",
    "123456",
    "01",
    "007",
    "2023",
    "2024",
    "2025",
    "2026",
    "!",
    "@",
    "#",
    "!!",
    "$",
]

COMMON_PREFIXES = [
    "",
    "!",
    "@",
    "#",
]


def apply_leet(word):
    variants = {word}
    chars = list(word.lower())
    positions = [i for i, c in enumerate(chars) if c in LEET_MAP]
    if not positions:
        return variants
    pools = [LEET_MAP[chars[i]] for i in positions]
    for combo in itertools.product(*pools):
        new_chars = list(chars)
        for pos, repl in zip(positions, combo):
            new_chars[pos] = repl
        variants.add("".join(new_chars))
    return variants


def case_variants(word):
    variants = {word, word.lower(), word.upper(), word.capitalize()}
    return variants


def build_mutated_set(base_words, use_leet=True, use_case=True,
                       prefixes=None, suffixes=None, min_len=4, max_len=32):
    prefixes = prefixes if prefixes is not None else COMMON_PREFIXES
    suffixes = suffixes if suffixes is not None else COMMON_SUFFIXES

    result = set()
    for word in base_words:
        word = word.strip()
        if not word:
            continue

        word_pool = {word}
        if use_case:
            word_pool |= case_variants(word)
        if use_leet:
            leeted = set()
            for w in word_pool:
                leeted |= apply_leet(w)
            word_pool |= leeted

        for w in word_pool:
            for pre in prefixes:
                for suf in suffixes:
                    candidate = f"{pre}{w}{suf}"
                    if min_len <= len(candidate) <= max_len:
                        result.add(candidate)

    return result


def load_wordlist_file(path):
    words = []
    if not path:
        return words
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    words.append(line)
    except OSError as exc:
        print(f"[!] Nao foi possivel ler o arquivo '{path}': {exc}", file=sys.stderr)
    return words


def generate_username_list(company_name=None, extra_names=None, include_defaults=True,
                            workgroup=None, hostname=None):
    users = set()
    if include_defaults:
        users |= set(DEFAULT_SMB_USERS)

    if company_name:
        base = company_name.lower().replace(" ", "")
        users.add(base)
        users.add(f"{base}admin")
        users.add(f"admin{base}")
        users.add(f"{base}01")

    if extra_names:
        for name in extra_names:
            name = name.strip().lower()
            if not name:
                continue
            users.add(name)
            users.add(f"{name}.adm")
            users.add(f"adm.{name}")
            # padrao nome.sobrenome / primeira letra + sobrenome, comuns
            # em contas de dominio Windows/Samba (ex: jsilva, j.silva)
            parts = re.split(r"[.\s_-]+", name)
            if len(parts) >= 2:
                first, last = parts[0], parts[-1]
                users.add(f"{first}.{last}")
                users.add(f"{first}{last}")
                users.add(f"{first[0]}{last}")
                users.add(f"{first[0]}.{last}")

    if workgroup:
        wg = workgroup.lower().replace(" ", "")
        users.add(wg)
        users.add(f"{wg}admin")
        users.add(f"{wg}-adm")
        users.add(f"adm_{wg}")

    if hostname:
        hn = hostname.lower().replace(" ", "")
        users.add(hn)
        users.add(f"{hn}$")  # formato de conta de maquina do AD/Samba
        users.add(f"{hn}admin")

    return sorted(users)


def generate_netbios_candidates(company_name=None, department_hint=None):
    """Gera possiveis nomes de workgroup/NetBIOS e hostname, uteis para
    orientar enumeracao (nmblookup/nbtscan) e para alimentar as proprias
    listas de usuario/senha acima com variacoes mais 'certeiras'."""
    candidates = {"WORKGROUP", "MSHOME", "HOME"}

    if company_name:
        base = re.sub(r"[^A-Za-z0-9]", "", company_name).upper()
        if base:
            candidates.add(base[:15])  # limite NetBIOS de 15 chars
            candidates.add(f"{base[:11]}-SRV")
            candidates.add(f"{base[:11]}-PDC")
            candidates.add(f"{base[:11]}-NAS")
            candidates.add(f"{base[:11]}-DC")

    if department_hint:
        dep = re.sub(r"[^A-Za-z0-9]", "", department_hint).upper()
        if dep:
            candidates.add(dep[:15])

    return sorted(candidates)


def filter_by_policy(passwords, require_upper=False, require_lower=False,
                      require_digit=False, require_special=False):
    """Filtra a wordlist para bater com politicas tipicas de complexidade
    (ex: Active Directory / Samba 'passwd chat'), deixando a lista bem
    menor e mais 'certeira' quando se sabe que a politica exige isso."""
    special_chars = set("!@#$%&*_-+=?")

    def ok(pw):
        if require_upper and not any(c.isupper() for c in pw):
            return False
        if require_lower and not any(c.islower() for c in pw):
            return False
        if require_digit and not any(c.isdigit() for c in pw):
            return False
        if require_special and not any(c in special_chars for c in pw):
            return False
        return True

    if not any([require_upper, require_lower, require_digit, require_special]):
        return passwords

    return [pw for pw in passwords if ok(pw)]


def generate_vendor_default_pairs():
    """Retorna pares (usuario, senha) de defaults de fabrica conhecidos
    publicamente, para checklist de 'dispositivo SMB com default nao
    trocado' (NAS, impressora, roteador com Samba embarcado etc.)."""
    return list(VENDOR_DEFAULT_CREDS)


def build_combo_list(users, passwords, max_pairs=None):
    """Monta uma lista no formato usuario:senha (formato aceito por
    hydra -C e crackmapexec --no-bruteforce em ambientes de laboratorio
    autorizados), combinando as listas de usuarios e senhas geradas."""
    combos = []
    for user in users:
        for pw in passwords:
            combos.append(f"{user}:{pw}")
            if max_pairs is not None and len(combos) >= max_pairs:
                return combos
    return combos


def _llm_build_prompt(context_text, num_words):
    return (
        "Voce e um assistente de apoio a um teste de seguranca autorizado "
        "(pentest/auditoria) contra um protocolo SMB/Samba proprio ou com "
        "autorizacao formal do dono do ambiente. Com base nas informacoes "
        "abaixo, coletadas via OSINT sobre o alvo, gere ate "
        f"{num_words} palavras-chave curtas e plausiveis (nomes, apelidos, "
        "datas relevantes, siglas, nomes de produto/projeto/setor, termos "
        "do dia a dia da empresa) que podem ter sido usadas como base para "
        "senhas ou nomes de usuario. Responda APENAS com uma palavra ou "
        "termo curto por linha, sem numeracao, sem marcadores, sem "
        "explicacoes e sem frases completas.\n\n"
        f"Informacoes do alvo (OSINT):\n{context_text.strip()}\n"
    )


def _llm_call_ollama(prompt, model, base_url, timeout):
    url = f"{base_url.rstrip('/')}/api/generate"
    payload = json.dumps({
        "model": model,
        "prompt": prompt,
        "stream": False,
    }).encode("utf-8")
    req = urllib.request.Request(
        url, data=payload, headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data.get("response", "")


def _llm_call_openai_compatible(prompt, model, api_key, base_url, timeout):
    url = f"{base_url.rstrip('/')}/chat/completions"
    payload = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.7,
    }).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"]


def llm_generate_candidate_words(context_text, provider="ollama", model=None,
                                  api_key=None, base_url=None, num_words=40,
                                  timeout=30):
    """Recurso 100% OPCIONAL. So e chamado se o usuario ativar --llm-enable
    e fornecer algum contexto (ex: informacoes coletadas via OSINT sobre
    o alvo: nomes de funcionarios, produtos, datas, jargoes internos).
    O LLM so SUGERE palavras-chave plausiveis em texto; nada aqui conecta,
    autentica ou ataca o alvo — a saida apenas alimenta a mutacao de
    senhas/usuarios ja existente no script. Falha de rede/API nao quebra
    a ferramenta: ela simplesmente segue sem as sugestoes do LLM.
    """
    if not context_text or not context_text.strip():
        return []

    prompt = _llm_build_prompt(context_text, num_words)

    try:
        if provider == "ollama":
            raw = _llm_call_ollama(
                prompt,
                model=model or "llama3",
                base_url=base_url or "http://localhost:11434",
                timeout=timeout,
            )
        elif provider == "openai-compatible":
            raw = _llm_call_openai_compatible(
                prompt,
                model=model or "gpt-4o-mini",
                api_key=api_key,
                base_url=base_url or "https://api.openai.com/v1",
                timeout=timeout,
            )
        else:
            print(f"[!] Provedor de LLM desconhecido: '{provider}'. "
                  f"Use 'ollama' ou 'openai-compatible'.", file=sys.stderr)
            return []
    except urllib.error.URLError as exc:
        print(f"[!] Nao foi possivel conectar ao LLM ({provider}): {exc}", file=sys.stderr)
        print("    Seguindo sem as sugestoes do LLM (etapa opcional).", file=sys.stderr)
        return []
    except Exception as exc:  # noqa: BLE001 - nunca derrubar a ferramenta por causa do LLM
        print(f"[!] Erro ao consultar o LLM ({provider}): {exc}", file=sys.stderr)
        print("    Seguindo sem as sugestoes do LLM (etapa opcional).", file=sys.stderr)
        return []

    words = []
    for line in raw.splitlines():
        line = line.strip(" \t-*•\u2022")
        line = re.sub(r"^\d+[\.\)]\s*", "", line)
        line = line.strip()
        if line and 1 < len(line) <= 64 and "\n" not in line:
            words.append(line)

    return words[:num_words]


def generate_password_list(company_name=None, extra_words=None,
                            wordlist_file=None, use_leet=True, use_case=True,
                            use_seasonal=True, use_keyboard=True,
                            workgroup=None, hostname=None,
                            min_len=4, max_len=32, max_entries=None,
                            require_upper=False, require_lower=False,
                            require_digit=False, require_special=False):
    base_words = list(COMMON_BASE_WORDS)

    if use_seasonal:
        base_words.extend(SEASONAL_WORDS)
    if use_keyboard:
        base_words.extend(KEYBOARD_WALKS)

    if company_name:
        base_words.append(company_name)
        base_words.append(company_name.replace(" ", ""))

    if workgroup:
        base_words.append(workgroup)
    if hostname:
        base_words.append(hostname)

    if extra_words:
        base_words.extend(extra_words)

    base_words.extend(load_wordlist_file(wordlist_file))

    passwords = build_mutated_set(
        base_words,
        use_leet=use_leet,
        use_case=use_case,
        min_len=min_len,
        max_len=max_len,
    )

    passwords = filter_by_policy(
        passwords,
        require_upper=require_upper,
        require_lower=require_lower,
        require_digit=require_digit,
        require_special=require_special,
    )

    passwords_sorted = sorted(passwords, key=lambda x: (len(x), x))

    if max_entries is not None and max_entries > 0:
        passwords_sorted = passwords_sorted[:max_entries]

    return passwords_sorted


def write_list(path, items):
    with open(path, "w", encoding="utf-8") as f:
        for item in items:
            f.write(item + "\n")


def print_banner():
    banner = r"""
=====================================================================
  Gerador de Wordlist - SMB / Samba (porta 445)
  Uso exclusivamente educacional e etico, em ambientes autorizados
  (laboratorios proprios, CTFs, pentests com autorizacao formal)
=====================================================================
"""
    print(banner)


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Gera wordlists (usuarios e senhas) para testes autorizados "
            "de autenticacao SMB/Samba (porta 445), uso educacional."
        )
    )
    parser.add_argument(
        "-c", "--company",
        help="Nome da empresa/alvo (usado para gerar variacoes de usuario/senha)",
        default=None,
    )
    parser.add_argument(
        "-n", "--names",
        help="Lista de nomes separados por virgula para gerar usuarios (ex: joao,maria)",
        default=None,
    )
    parser.add_argument(
        "-w", "--wordlist",
        help="Caminho para um arquivo de palavras extra (uma por linha) para combinar nas senhas",
        default=None,
    )
    parser.add_argument(
        "-g", "--workgroup",
        help="Workgroup/NetBIOS do alvo (ex: WORKGROUP, EMPRESA-SRV), usado para refinar usuarios/senhas",
        default=None,
    )
    parser.add_argument(
        "-H", "--hostname",
        help="Hostname/NetBIOS name da maquina alvo, usado para refinar usuarios/senhas",
        default=None,
    )
    parser.add_argument(
        "--no-leet",
        action="store_true",
        help="Desativa substituicoes leet speak (a->4, e->3, etc.)",
    )
    parser.add_argument(
        "--no-case",
        action="store_true",
        help="Desativa variacoes de maiusculas/minusculas",
    )
    parser.add_argument(
        "--no-seasonal",
        action="store_true",
        help="Desativa palavras sazonais (meses/estacoes, ex: Verao2026)",
    )
    parser.add_argument(
        "--no-keyboard",
        action="store_true",
        help="Desativa sequencias de teclado (qwerty123, asdf1234, etc.)",
    )
    parser.add_argument(
        "--require-upper",
        action="store_true",
        help="Mantem na lista final apenas senhas com ao menos 1 letra maiuscula",
    )
    parser.add_argument(
        "--require-lower",
        action="store_true",
        help="Mantem na lista final apenas senhas com ao menos 1 letra minuscula",
    )
    parser.add_argument(
        "--require-digit",
        action="store_true",
        help="Mantem na lista final apenas senhas com ao menos 1 digito",
    )
    parser.add_argument(
        "--require-special",
        action="store_true",
        help="Mantem na lista final apenas senhas com ao menos 1 caractere especial",
    )
    parser.add_argument(
        "--policy-ad",
        action="store_true",
        help="Atalho: aplica a politica de complexidade padrao do Active Directory "
             "(maiuscula + minuscula + digito, min-len 8)",
    )
    parser.add_argument(
        "--gen-shares",
        action="store_true",
        help="Tambem gera um arquivo com nomes de compartilhamento (shares) SMB comuns",
    )
    parser.add_argument(
        "--gen-netbios",
        action="store_true",
        help="Tambem gera um arquivo com candidatos de workgroup/NetBIOS name",
    )
    parser.add_argument(
        "--gen-vendor-defaults",
        action="store_true",
        help="Tambem gera um arquivo com credenciais padrao de fabrica (usuario:senha) "
             "documentadas publicamente para dispositivos com SMB embarcado",
    )
    parser.add_argument(
        "--gen-combo",
        action="store_true",
        help="Tambem gera um arquivo combo usuario:senha (formato hydra -C / crackmapexec)",
    )
    parser.add_argument(
        "--combo-max-pairs",
        type=int,
        default=20000,
        help="Numero maximo de pares usuario:senha no arquivo combo (padrao: 20000)",
    )
    parser.add_argument(
        "--llm-enable",
        action="store_true",
        help="Ativa (de forma OPCIONAL) o uso de um modelo de IA/LLM para sugerir "
             "palavras-chave com base no contexto/OSINT informado em --llm-context",
    )
    parser.add_argument(
        "--llm-provider",
        choices=["ollama", "openai-compatible"],
        default="ollama",
        help="Provedor do LLM: 'ollama' (local, padrao, sem API key) ou "
             "'openai-compatible' (qualquer API compativel, requer --llm-api-key)",
    )
    parser.add_argument(
        "--llm-model",
        default=None,
        help="Nome do modelo no provedor escolhido (ex: llama3, mistral, gpt-4o-mini)",
    )
    parser.add_argument(
        "--llm-base-url",
        default=None,
        help="URL base da API do LLM (padrao: http://localhost:11434 para ollama, "
             "https://api.openai.com/v1 para openai-compatible)",
    )
    parser.add_argument(
        "--llm-api-key",
        default=None,
        help="API key do provedor LLM (tambem pode vir da variavel de ambiente LLM_API_KEY)",
    )
    parser.add_argument(
        "--llm-context",
        default=None,
        help="Texto livre com informacoes/OSINT sobre o alvo (nomes, produtos, datas, "
             "jargoes) para o LLM sugerir palavras-chave mais precisas",
    )
    parser.add_argument(
        "--llm-context-file",
        default=None,
        help="Arquivo de texto com informacoes/OSINT sobre o alvo (alternativa a --llm-context)",
    )
    parser.add_argument(
        "--llm-num-words",
        type=int,
        default=40,
        help="Numero maximo de palavras-chave que o LLM deve sugerir (padrao: 40)",
    )
    parser.add_argument(
        "--min-len",
        type=int,
        default=4,
        help="Tamanho minimo das senhas geradas (padrao: 4)",
    )
    parser.add_argument(
        "--max-len",
        type=int,
        default=20,
        help="Tamanho maximo das senhas geradas (padrao: 20)",
    )
    parser.add_argument(
        "--max-entries",
        type=int,
        default=50000,
        help="Numero maximo de senhas na wordlist final (padrao: 50000, 0 = sem limite)",
    )
    parser.add_argument(
        "-o", "--output-dir",
        default="smb_wordlists",
        help="Diretorio de saida para os arquivos gerados (padrao: smb_wordlists)",
    )
    parser.add_argument(
        "--users-filename",
        default="usuarios_smb.txt",
        help="Nome do arquivo de usuarios gerado",
    )
    parser.add_argument(
        "--passwords-filename",
        default="senhas_smb.txt",
        help="Nome do arquivo de senhas gerado",
    )

    args = parser.parse_args()
    print_banner()

    print(
        "[!] Esta ferramenta deve ser usada SOMENTE em ambientes onde voce "
        "tem autorizacao explicita para realizar testes de seguranca.\n"
        "    O uso nao autorizado contra sistemas de terceiros e ilegal.\n"
    )

    names = None
    if args.names:
        names = [n.strip() for n in args.names.split(",") if n.strip()]

    min_len = args.min_len
    require_upper = args.require_upper
    require_lower = args.require_lower
    require_digit = args.require_digit
    require_special = args.require_special

    if args.policy_ad:
        require_upper = True
        require_lower = True
        require_digit = True
        min_len = max(min_len, 8)

    llm_words = []
    if args.llm_enable:
        context_text = args.llm_context or ""
        if args.llm_context_file:
            file_words = load_wordlist_file(args.llm_context_file)
            # load_wordlist_file le linha a linha; aqui queremos o texto
            # corrido, entao tentamos ler o arquivo bruto tambem.
            try:
                with open(args.llm_context_file, "r", encoding="utf-8", errors="ignore") as f:
                    context_text = (context_text + "\n" + f.read()).strip()
            except OSError as exc:
                print(f"[!] Nao foi possivel ler --llm-context-file: {exc}", file=sys.stderr)

        api_key = args.llm_api_key or os.environ.get("LLM_API_KEY")

        if not context_text.strip():
            print(
                "[!] --llm-enable ativado, mas nenhum contexto foi informado "
                "(--llm-context ou --llm-context-file). Pulando sugestoes do LLM.",
                file=sys.stderr,
            )
        else:
            print(f"[*] Consultando LLM ({args.llm_provider}) para sugerir palavras-chave...")
            llm_words = llm_generate_candidate_words(
                context_text,
                provider=args.llm_provider,
                model=args.llm_model,
                api_key=api_key,
                base_url=args.llm_base_url,
                num_words=args.llm_num_words,
            )
            if llm_words:
                print(f"    -> {len(llm_words)} palavras-chave sugeridas pelo LLM")
            else:
                print("    -> nenhuma sugestao aproveitavel do LLM (seguindo normalmente)")

    os.makedirs(args.output_dir, exist_ok=True)

    print("[*] Gerando lista de usuarios...")
    names_for_users = list(names) if names else []
    names_for_users.extend(llm_words)
    users = generate_username_list(
        company_name=args.company,
        extra_names=names_for_users or None,
        include_defaults=True,
        workgroup=args.workgroup,
        hostname=args.hostname,
    )
    users_path = os.path.join(args.output_dir, args.users_filename)
    write_list(users_path, users)
    print(f"    -> {len(users)} usuarios gerados em: {users_path}")

    print("[*] Gerando lista de senhas...")
    words_for_passwords = list(names) if names else []
    words_for_passwords.extend(llm_words)
    passwords = generate_password_list(
        company_name=args.company,
        extra_words=words_for_passwords or None,
        wordlist_file=args.wordlist,
        use_leet=not args.no_leet,
        use_case=not args.no_case,
        use_seasonal=not args.no_seasonal,
        use_keyboard=not args.no_keyboard,
        workgroup=args.workgroup,
        hostname=args.hostname,
        min_len=min_len,
        max_len=args.max_len,
        max_entries=args.max_entries if args.max_entries > 0 else None,
        require_upper=require_upper,
        require_lower=require_lower,
        require_digit=require_digit,
        require_special=require_special,
    )
    passwords_path = os.path.join(args.output_dir, args.passwords_filename)
    write_list(passwords_path, passwords)
    print(f"    -> {len(passwords)} senhas geradas em: {passwords_path}")

    if args.gen_shares:
        shares_path = os.path.join(args.output_dir, "shares_smb.txt")
        write_list(shares_path, COMMON_SMB_SHARES)
        print(f"[*] Shares SMB comuns -> {len(COMMON_SMB_SHARES)} itens em: {shares_path}")

    if args.gen_netbios:
        netbios = generate_netbios_candidates(
            company_name=args.company,
            department_hint=args.workgroup,
        )
        netbios_path = os.path.join(args.output_dir, "netbios_candidatos.txt")
        write_list(netbios_path, netbios)
        print(f"[*] Candidatos NetBIOS/workgroup -> {len(netbios)} itens em: {netbios_path}")

    if args.gen_vendor_defaults:
        pairs = generate_vendor_default_pairs()
        vendor_path = os.path.join(args.output_dir, "defaults_fabricante.txt")
        write_list(vendor_path, [f"{u}:{p}" for u, p in pairs])
        print(f"[*] Defaults de fabricante (user:pass) -> {len(pairs)} itens em: {vendor_path}")

    if args.gen_combo:
        combos = build_combo_list(users, passwords, max_pairs=args.combo_max_pairs)
        combo_path = os.path.join(args.output_dir, "combo_user_pass.txt")
        write_list(combo_path, combos)
        print(f"[*] Lista combo usuario:senha -> {len(combos)} pares em: {combo_path}")

    print(
        "\n[*] Exemplo de uso em laboratorio autorizado:\n"
        "    smbclient -L //<alvo>/ -U <usuario_da_lista>\n"
        "    nmblookup -A <alvo>                 # descobrir workgroup/NetBIOS real\n"
        "    crackmapexec smb <alvo> -u usuarios_smb.txt -p senhas_smb.txt\n"
        "    hydra -C combo_user_pass.txt smb://<alvo>\n"
        "    (sempre em ambiente com autorizacao formal, nunca contra terceiros)\n"
    )

    print(f"[+] Concluido em {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")


if __name__ == "__main__":
    main()