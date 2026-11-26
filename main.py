from pymongo.errors import ConnectionFailure
from pymongo.errors import DuplicateKeyError
from pymongo.errors import WriteError
from pymongo.errors import PyMongoError
from getpass import getpass
from bson.json_util import dumps

from dotenv import load_dotenv, find_dotenv
import os
import sys
from pymongo import MongoClient, ReturnDocument
from datetime import datetime
from bson.decimal128 import Decimal128

load_dotenv(find_dotenv())
connection_string = os.getenv("MONGODB_URI")
if not connection_string:
    print("Erro: MONGODB_URI não encontrado no .env.")
    sys.exit(1)

client = MongoClient(connection_string, serverSelectionTimeoutMS=5000)

try:
    client.admin.command("ping")
    print("Connected to MongoDB")

    database = client.universidade
    usuario_collection = database.usuario
    estudante_collection = database.estudante
    curso_collection = database.curso

except ConnectionFailure as e:
    print(f"Falha ao conectar com o mongoDB: {e}")
    sys.exit(1)


def create(): #vou fazer uma funcao geral, que vai receber a colecao e a partir dela vai ver por onde seguir

    print("--INSERIR EM:--")
    print("1-ESTUDANTE")
    print("2-VINCULO")
    print("3-USUARIO")
    print("4-CURSO")
    opcao = input("Escolha uma opcao: ").strip()

    match opcao:

        case "1":
            matricula = input("Digite a matrícula (ex.: E101, até 7 caracteres): ").strip().upper()
            while matricula == "" or len(matricula) > 7:
                matricula = input("Matrícula inválida. Texto não vazio, até 7 caracteres: ").strip().upper()

            cpf = input("Insira o CPF do estudante (só números): ").strip()
            while not cpf.isdigit() or len(cpf) > 13:
                cpf = input("CPF inválido. Insira só números (até 13 dígitos): ").strip()

            if not usuario_collection.find_one({"_id": cpf}):
                print("Não existe usuário com esse CPF. Cadastre o usuário primeiro.")
            else:
                ano_atual = datetime.now().year
                ano_texto = input("Digite o ano de ingresso (4 dígitos): ").strip()
                while not ano_texto.isdigit() or len(ano_texto) != 4 or int(ano_texto) < 2000 or int(ano_texto) > ano_atual:
                    ano_texto = input(f"Ano inválido. Insira um ano entre 2000 e {ano_atual}: ").strip()
                ano_ingresso = int(ano_texto)

                mc_texto = input("Digite o MC do estudante (0–99) ou Enter para pular: ").strip()
                mc = None
                while mc_texto != "":
                    if mc_texto.isdigit() and 0 <= int(mc_texto) <= 99:
                        mc = Decimal128(str(int(mc_texto)))
                        break
                    mc_texto = input("MC inválido. Insira um inteiro de 0 a 99 ou Enter para pular: ").strip()

                doc = {
                    "_id": matricula,
                    "anoIngresso": ano_ingresso,
                    "cpf": cpf,
                    "mc": mc,
                    "vinculos": [],
                }

                try:
                    estudante_collection.insert_one(doc)
                    print("Estudante inserido:")
                    print(dumps(estudante_collection.find_one({"_id": matricula}), indent=2, ensure_ascii=False))
                except DuplicateKeyError as e:
                    if "cpf" in e.details.get("keyPattern", {}):
                        print("Erro: esse CPF já pertence a outro estudante.")
                    else:
                        print("Erro: já existe um estudante com essa matrícula.")
                except WriteError as e:
                    print("Erro: o documento violou as regras do banco (validador):", e.details.get("errmsg"))

        case "2":
            # --- passo 1: matrícula e busca do estudante ---
            matricula = input("Digite a matrícula do estudante (ex.: E101): ").strip().upper()
            while matricula == "" or len(matricula) > 7:
                matricula = input("Matrícula inválida. Texto não vazio, até 7 caracteres: ").strip().upper()

            estudante = estudante_collection.find_one({"_id": matricula})
            if not estudante:
                print("Estudante não encontrado.")
            else:
                print("Vínculos atuais:")
                for v in estudante.get("vinculos", []):
                    print(f"  idvinculo={v.get('idvinculo')}  curso={v.get('curso')}  status={v.get('status')}")

                # --- passo 2: curso (FK opcional) ---
                print("\nCursos disponíveis:")
                for c in curso_collection.find({}, {"nome": 1}):
                    print(f"  {c['_id']} - {c['nome']}")

                curso_id = None
                curso_texto = input("ID do curso (Enter para pular): ").strip()
                while curso_texto != "":
                    if curso_texto.isdigit():
                        cid = int(curso_texto)
                        if curso_collection.find_one({"_id": cid}):
                            curso_id = cid
                            break
                        else:
                            curso_texto = input("Curso não encontrado. Digite outro ID ou Enter para pular: ").strip()
                    else:
                        curso_texto = input("ID inválido. Digite um número inteiro ou Enter para pular: ").strip()

                # --- passo 3: dataEntrada (opcional) ---
                data_entrada = None
                texto = input("Data de entrada (dd/mm/aaaa) ou Enter para pular: ").strip()
                while texto != "":
                    try:
                        data_entrada = datetime.strptime(texto, "%d/%m/%Y")
                        break
                    except ValueError:
                        texto = input("Data inválida. Use dd/mm/aaaa ou Enter para pular: ").strip()

                # --- passo 4: status (opcional) ---
                opcoes_status = {"1": "Ativo", "2": "Cancelada", "3": "Formando", "4": "Graduado"}
                escolha = input("Status: 1-Ativo  2-Cancelada  3-Formando  4-Graduado  (Enter para pular)\n> ").strip()
                while escolha != "" and escolha not in opcoes_status:
                    escolha = input("Opção inválida. Digite 1, 2, 3, 4 ou Enter para pular: ").strip()
                status = opcoes_status[escolha] if escolha else None

                # --- passo 5: dataSaida (opcional, não pode ser anterior a dataEntrada) ---
                data_saida = None
                texto = input("Data de saída (dd/mm/aaaa) ou Enter para pular: ").strip()
                while texto != "":
                    try:
                        ds = datetime.strptime(texto, "%d/%m/%Y")
                        if data_entrada and ds < data_entrada:
                            texto = input("Data de saída não pode ser anterior à data de entrada. Tente novamente ou Enter para pular: ").strip()
                        else:
                            data_saida = ds
                            break
                    except ValueError:
                        texto = input("Data inválida. Use dd/mm/aaaa ou Enter para pular: ").strip()

                # --- passo 6: contador idvinculo (só após tudo validado) ---
                contador = database.contadores.find_one_and_update(
                    {"_id": "vinculo"},
                    {"$inc": {"valor": 1}},
                    return_document=ReturnDocument.AFTER,
                )
                if not contador:
                    print("Contador 'vinculo' não existe. Crie com db.contadores.insertOne({_id: 'vinculo', valor: 13})")
                else:
                    novo_idvinculo = contador["valor"]

                    # --- passo 7: $push no array vinculos ---
                    vinculo = {
                        "idvinculo": novo_idvinculo,
                        "curso": curso_id,
                        "dataEntrada": data_entrada,
                        "status": status,
                        "dataSaida": data_saida,
                    }

                    try:
                        resultado = estudante_collection.update_one(
                            {"_id": matricula},
                            {"$push": {"vinculos": vinculo}},
                        )
                        if resultado.matched_count != 1:
                            print("Erro: estudante não encontrado no momento do insert.")
                        else:
                            # --- passo 8: imprimir efeito ---
                            print("Vínculo inserido. Vínculos atuais do estudante:")
                            atualizado = estudante_collection.find_one({"_id": matricula})
                            for v in atualizado.get("vinculos", []):
                                print(dumps(v, indent=2, ensure_ascii=False))
                    except DuplicateKeyError as e:
                        print("Erro: já existe um vínculo com esse idvinculo.")
                    except WriteError as e:
                        print("Erro: o documento violou as regras do banco (validador):", e.details.get("errmsg"))

        case "3":
            # CPF: obrigatório, só dígitos, até 13 (domínio tipo_cpf)
            cpf = input("Insira o CPF (só números): ").strip()
            while not cpf.isdigit() or len(cpf) > 13:  # o while sozinho já cobre o "if"
                cpf = input("CPF inválido. Insira só números (até 13 dígitos): ").strip()

            # nome: NOT NULL
            nome = input("Digite o nome do usuario: ").strip()
            while nome == "":
                nome = input("Nome não pode ser vazio. Digite o nome: ").strip()

            # data: opcional, mas se vier tem que ser válida
            data = None
            texto = input("Digite a data de nascimento (dd/mm/aaaa) ou Enter para pular: ").strip()
            while texto != "":
                try:
                    data = datetime.strptime(texto, "%d/%m/%Y")  # converte aqui, não no dicionário
                    break
                except ValueError:
                    texto = input("Data inválida. Use dd/mm/aaaa ou Enter para pular: ").strip()

            # email e telefone: sempre lista (pode ser vazia)
            email = input("Digite o email do usuario (Enter para pular): ").strip()
            emails = [email] if email else []

            telefone = input("Digite o telefone do usuario (Enter para pular): ").strip()
            telefones = [telefone] if telefone else []

            # login: opcional e único -> vazio vira None (o índice aceita vários null, mas não vários "")
            login = input("Digite o login do usuario: ").strip() or None

            senha = getpass("Digite a senha do usuario: ") or None

            doc = {
                "_id": cpf,
                "nome": nome,
                "dataNascimento": data,  # já é datetime ou None
                "email": emails,
                "telefone": telefones,
                "login": login,
                "senha": senha,
            }

            try:
                usuario_collection.insert_one(doc)
                print("Usuário inserido:")
                print(dumps(usuario_collection.find_one({"_id": cpf}, {"senha": 0}), indent=2, ensure_ascii=False))
            except DuplicateKeyError as e:
                if "login" in e.details.get("keyPattern", {}):
                    print("Erro: já existe um usuário com esse login.")
                else:
                    print("Erro: já existe um usuário com esse CPF.")
            except WriteError as e:
                print("Erro: o documento violou as regras do banco (validador):", e.details.get("errmsg"))


        case "4":
            nome = input("Digite o nome do curso: ").strip()
            while nome == "":
                nome = input("Nome não pode ser vazio. Digite o nome: ").strip()

            opcoes_turno = {"1": "Matutino", "2": "Vespertino", "3": "Noturno", "4": "Turno Indefinido"}
            escolha = input("Turno: 1 - Matutino  2 - Vespertino  3 - Noturno  4 - Turno Indefinido\n> ").strip()
            while escolha not in opcoes_turno:
                escolha = input("Opção inválida. Digite 1, 2, 3 ou 4: ").strip()
            turno = opcoes_turno[escolha]

            campus = input("Digite o nome do campus (Enter para pular): ").strip() or None

            opcoes_grau = {"1": "Bacharelado", "2": "Licenciatura Plena"}
            escolha = input("Grau: 1 - Bacharelado  2 - Licenciatura Plena  (Enter para pular)\n> ").strip()
            while escolha != "" and escolha not in opcoes_grau:
                escolha = input("Opção inválida. Digite 1, 2 ou Enter para pular: ").strip()
            grau = opcoes_grau[escolha] if escolha else None

            opcoes_nivel = {"1": "Graduação", "2": "Mestrado", "3": "Doutorado", "4": "Lato"}
            escolha = input("Nível: 1 - Graduação  2 - Mestrado  3 - Doutorado  4 - Lato  (Enter para pular)\n> ").strip()
            while escolha != "" and escolha not in opcoes_nivel:
                escolha = input("Opção inválida. Digite 1, 2, 3, 4 ou Enter para pular: ").strip()
            nivel = opcoes_nivel[escolha] if escolha else None

            contador = database.contadores.find_one_and_update(
                {"_id": "curso"},
                {"$inc": {"valor": 1}},
                return_document=ReturnDocument.AFTER,
            )
            if not contador:
                print("Contador 'curso' não existe. Crie com db.contadores.insertOne({_id: 'curso', valor: 5})")
            else:
                novo_id = contador["valor"]
                doc = {
                    "_id": novo_id,
                    "nome": nome,
                    "turno": turno,
                    "campus": campus,
                    "grau": grau,
                    "nivel": nivel,
                }
                try:
                    curso_collection.insert_one(doc)
                    print("Curso inserido:")
                    print(dumps(curso_collection.find_one({"_id": novo_id}), indent=2, ensure_ascii=False))
                except DuplicateKeyError:
                    print("Erro: já existe um curso com essa combinação de nome, turno, campus e nível.")
                except WriteError as e:
                    print("Erro: o documento violou as regras do banco (validador):", e.details.get("errmsg"))

        case _:
            print("Opcao invalida, tente novamente!")


def read():
    print("1--Consultar Estudante--")
    print("2--Consultar Vinculo--")
    print("3--Consultar Usuario--")
    print("4--Consultar Curso--")
    opcao = input("Escolha uma opcao: ").strip()

    match opcao:

        case "1":
            modo = input("1-Buscar por chave  2-Listar todos\n> ").strip()
            if modo == "1":
                matricula = input("Digite a matricula que deseja buscar: ").strip().upper()
                aluno = estudante_collection.find_one({"_id": matricula})
                if aluno is not None:
                    print(dumps(aluno, indent=2, ensure_ascii=False))
                else:
                    print("Aluno nao encontrado")
            elif modo == "2":
                docs = list(estudante_collection.find({}).sort("_id", 1))
                if not docs:
                    print("Nenhum registro encontrado.")
                else:
                    for doc in docs:
                        print(dumps(doc, indent=2, ensure_ascii=False))
                    print(f"Total: {len(docs)}")
            else:
                print("Opção inválida.")

        case "2":
            modo = input("1-Buscar por chave  2-Listar todos\n> ").strip()
            if modo == "1":
                matricula = input("Digite a matrícula do estudante: ").strip().upper()
                while matricula == "" or len(matricula) > 7:
                    matricula = input("Matrícula inválida. Texto não vazio, até 7 caracteres: ").strip().upper()

                id_texto = input("Digite o idvinculo que deseja buscar: ").strip()
                while not id_texto.isdigit():
                    id_texto = input("ID inválido. Insira um número inteiro: ").strip()
                idvinculo = int(id_texto)

                estudante = estudante_collection.find_one(
                    {"_id": matricula, "vinculos.idvinculo": idvinculo},
                    {"vinculos.$": 1},
                )
                if not estudante or not estudante.get("vinculos"):
                    print("Vínculo não encontrado.")
                else:
                    print(dumps(estudante["vinculos"][0], indent=2, ensure_ascii=False))
            elif modo == "2":
                pipeline = [
                    {"$unwind": "$vinculos"},
                    {"$lookup": {"from": "curso", "localField": "vinculos.curso",
                                 "foreignField": "_id", "as": "cursoInfo"}},
                    {"$project": {"_id": 0, "matricula": "$_id",
                                  "idvinculo": "$vinculos.idvinculo",
                                  "curso": "$vinculos.curso",
                                  "nomeCurso": {"$first": "$cursoInfo.nome"},
                                  "dataEntrada": "$vinculos.dataEntrada",
                                  "status": "$vinculos.status",
                                  "dataSaida": "$vinculos.dataSaida"}},
                    {"$sort": {"idvinculo": 1}},
                ]
                docs = list(estudante_collection.aggregate(pipeline))
                if not docs:
                    print("Nenhum registro encontrado.")
                else:
                    for doc in docs:
                        print(dumps(doc, indent=2, ensure_ascii=False))
                    print(f"Total: {len(docs)}")
            else:
                print("Opção inválida.")

        case "3":
            modo = input("1-Buscar por chave  2-Listar todos\n> ").strip()
            if modo == "1":
                cpf = input("Digite o CPF do usuário (só números): ").strip()
                while not cpf.isdigit() or len(cpf) > 13:
                    cpf = input("CPF inválido. Insira só números (até 13 dígitos): ").strip()

                usuario = usuario_collection.find_one({"_id": cpf}, {"senha": 0})
                if not usuario:
                    print("Usuário não encontrado.")
                else:
                    print(dumps(usuario, indent=2, ensure_ascii=False))
            elif modo == "2":
                docs = list(usuario_collection.find({}, {"senha": 0}).sort("nome", 1))
                if not docs:
                    print("Nenhum registro encontrado.")
                else:
                    for doc in docs:
                        print(dumps(doc, indent=2, ensure_ascii=False))
                    print(f"Total: {len(docs)}")
            else:
                print("Opção inválida.")

        case "4":
            modo = input("1-Buscar por chave  2-Listar todos\n> ").strip()
            if modo == "1":
                id_texto = input("Digite o ID do curso: ").strip()
                while not id_texto.isdigit():
                    id_texto = input("ID inválido. Insira um número inteiro: ").strip()
                id_curso = int(id_texto)

                curso = curso_collection.find_one({"_id": id_curso})
                if not curso:
                    print("Curso não encontrado.")
                else:
                    print(dumps(curso, indent=2, ensure_ascii=False))
            elif modo == "2":
                docs = list(curso_collection.find({}).sort("_id", 1))
                if not docs:
                    print("Nenhum registro encontrado.")
                else:
                    for doc in docs:
                        print(dumps(doc, indent=2, ensure_ascii=False))
                    print(f"Total: {len(docs)}")
            else:
                print("Opção inválida.")

        case _:
            print("Opção inválida, tente novamente!")


def update():
    print("--ATUALIZAR:--")
    print("1-ESTUDANTE")
    print("2-VINCULO")
    print("3-USUARIO")
    print("4-CURSO")
    opcao = input("Escolha uma opcao: ").strip()

    match opcao:

        case "1":
            matricula = input("Digite a matrícula do estudante: ").strip().upper()
            while matricula == "" or len(matricula) > 7:
                matricula = input("Matrícula inválida. Texto não vazio, até 7 caracteres: ").strip().upper()

            estudante = estudante_collection.find_one({"_id": matricula})
            if not estudante:
                print("Estudante não encontrado.")
            else:
                print("Documento atual:")
                print(dumps(estudante, indent=2, ensure_ascii=False))

                campos = {}

                # anoIngresso
                ano_atual = datetime.now().year
                ano_texto = input("Atualizar ano de ingresso (Enter para pular): ").strip()
                while ano_texto != "":
                    if ano_texto.isdigit() and len(ano_texto) == 4 and int(ano_texto) <= ano_atual and int(ano_texto) >= 2000:
                        campos["anoIngresso"] = int(ano_texto)
                        break
                    ano_texto = input(f"Ano inválido. 4 dígitos até {ano_atual} ou Enter para pular: ").strip()

                # mc
                mc_texto = input("Atualizar MC (Enter para pular): ").strip()
                while mc_texto != "":
                    if mc_texto.isdigit() and 0 <= int(mc_texto) <= 99:
                        campos["mc"] = Decimal128(str(int(mc_texto)))
                        break
                    mc_texto = input("MC inválido. Insira 0–99 ou Enter para pular: ").strip()

                if not campos:
                    print("Nenhum campo alterado.")
                else:
                    try:
                        estudante_collection.update_one({"_id": matricula}, {"$set": campos})
                        print("Estudante atualizado:")
                        print(dumps(estudante_collection.find_one({"_id": matricula}), indent=2, ensure_ascii=False))
                    except WriteError as e:
                        print("Erro: validador do banco:", e.details.get("errmsg"))

        case "2":
            matricula = input("Digite a matrícula do estudante: ").strip().upper()
            while matricula == "" or len(matricula) > 7:
                matricula = input("Matrícula inválida. Texto não vazio, até 7 caracteres: ").strip().upper()

            id_texto = input("Digite o idvinculo a alterar: ").strip()
            while not id_texto.isdigit():
                id_texto = input("ID inválido. Insira um número inteiro: ").strip()
            idvinculo = int(id_texto)

            estudante = estudante_collection.find_one(
                {"_id": matricula, "vinculos.idvinculo": idvinculo},
                {"vinculos.$": 1},
            )
            if not estudante or not estudante.get("vinculos"):
                print("Vínculo não encontrado.")
            else:
                vinculo_atual = estudante["vinculos"][0]
                print("Vínculo atual:")
                print(dumps(vinculo_atual, indent=2, ensure_ascii=False))

                campos = {}

                # curso (FK opcional)
                print("\nCursos disponíveis:")
                for c in curso_collection.find({}, {"nome": 1}):
                    print(f"  {c['_id']} - {c['nome']}")
                curso_texto = input("Atualizar curso — ID, 'null' para remover ou Enter para pular: ").strip()
                if curso_texto.lower() == "null":
                    campos["vinculos.$[v].curso"] = None
                elif curso_texto != "":
                    while True:
                        if curso_texto.isdigit() and curso_collection.find_one({"_id": int(curso_texto)}):
                            campos["vinculos.$[v].curso"] = int(curso_texto)
                            break
                        curso_texto = input("Curso não encontrado. Outro ID, 'null' ou Enter para pular: ").strip()
                        if curso_texto == "":
                            break
                        if curso_texto.lower() == "null":
                            campos["vinculos.$[v].curso"] = None
                            break

                # dataEntrada
                data_entrada_ref = vinculo_atual.get("dataEntrada")
                texto = input("Atualizar dataEntrada dd/mm/aaaa — 'null' para remover ou Enter para pular: ").strip()
                if texto.lower() == "null":
                    campos["vinculos.$[v].dataEntrada"] = None
                    data_entrada_ref = None
                elif texto != "":
                    while True:
                        try:
                            data_entrada_ref = datetime.strptime(texto, "%d/%m/%Y")
                            campos["vinculos.$[v].dataEntrada"] = data_entrada_ref
                            break
                        except ValueError:
                            texto = input("Data inválida. Use dd/mm/aaaa, 'null' ou Enter para pular: ").strip()
                            if texto == "":
                                break
                            if texto.lower() == "null":
                                campos["vinculos.$[v].dataEntrada"] = None
                                data_entrada_ref = None
                                break

                # status
                opcoes_status = {"1": "Ativo", "2": "Cancelada", "3": "Formando", "4": "Graduado"}
                escolha = input("Atualizar status — 1-Ativo 2-Cancelada 3-Formando 4-Graduado ou Enter para pular: ").strip()
                while escolha != "" and escolha not in opcoes_status:
                    escolha = input("Opção inválida. Digite 1–4 ou Enter para pular: ").strip()
                if escolha:
                    campos["vinculos.$[v].status"] = opcoes_status[escolha]

                # dataSaida
                texto = input("Atualizar dataSaida dd/mm/aaaa — 'null' para remover ou Enter para pular: ").strip()
                if texto.lower() == "null":
                    campos["vinculos.$[v].dataSaida"] = None
                elif texto != "":
                    while True:
                        try:
                            ds = datetime.strptime(texto, "%d/%m/%Y")
                            if data_entrada_ref and ds < data_entrada_ref:
                                texto = input("dataSaida não pode ser anterior a dataEntrada. Tente novamente, 'null' para remover ou Enter para pular: ").strip()
                                if texto == "":
                                    break
                                if texto.lower() == "null":
                                    campos["vinculos.$[v].dataSaida"] = None
                                    break
                            else:
                                campos["vinculos.$[v].dataSaida"] = ds
                                break
                        except ValueError:
                            texto = input("Data inválida. Use dd/mm/aaaa, 'null' ou Enter para pular: ").strip()
                            if texto == "":
                                break
                            if texto.lower() == "null":
                                campos["vinculos.$[v].dataSaida"] = None
                                break

                if not campos:
                    print("Nenhum campo alterado.")
                else:
                    entrada_final = campos.get("vinculos.$[v].dataEntrada", vinculo_atual.get("dataEntrada"))
                    saida_final   = campos.get("vinculos.$[v].dataSaida",   vinculo_atual.get("dataSaida"))
                    if entrada_final and saida_final and saida_final < entrada_final:
                        print("Erro: dataSaida anterior a dataEntrada. Nada foi alterado.")
                    else:
                        try:
                            resultado = estudante_collection.update_one(
                                {"_id": matricula},
                                {"$set": campos},
                                array_filters=[{"v.idvinculo": idvinculo}],
                            )
                            if resultado.matched_count != 1:
                                print("Erro: estudante não encontrado.")
                            else:
                                atualizado = estudante_collection.find_one(
                                    {"_id": matricula, "vinculos.idvinculo": idvinculo},
                                    {"vinculos.$": 1},
                                )
                                print("Vínculo atualizado:")
                                print(dumps(atualizado["vinculos"][0], indent=2, ensure_ascii=False))
                        except WriteError as e:
                            print("Erro: validador do banco:", e.details.get("errmsg"))

        case "3": #as operacoes de remover telefone e email estao aqui, para no caso de mais de um email ou telefone
            cpf = input("Digite o CPF do usuário (só números): ").strip()
            while not cpf.isdigit() or len(cpf) > 13:
                cpf = input("CPF inválido. Insira só números (até 13 dígitos): ").strip()

            usuario = usuario_collection.find_one({"_id": cpf}, {"senha": 0})
            if not usuario:
                print("Usuário não encontrado.")
            else:
                print("Documento atual (senha omitida):")
                print(dumps(usuario, indent=2, ensure_ascii=False))

                campos = {}

                nome = input("Atualizar nome (Enter para pular): ").strip()
                if nome:
                    campos["nome"] = nome

                texto = input("Atualizar dataNascimento dd/mm/aaaa — 'null' para remover ou Enter para pular: ").strip()
                if texto.lower() == "null":
                    campos["dataNascimento"] = None
                elif texto != "":
                    while True:
                        try:
                            campos["dataNascimento"] = datetime.strptime(texto, "%d/%m/%Y")
                            break
                        except ValueError:
                            texto = input("Data inválida. Use dd/mm/aaaa, 'null' ou Enter para pular: ").strip()
                            if texto == "":
                                break
                            if texto.lower() == "null":
                                campos["dataNascimento"] = None
                                break

                add_to_set = {}
                pull_ops   = {}

                add_email = input("Adicionar email (Enter para pular): ").strip()
                if add_email:
                    if usuario.get("email") is None:
                        campos["email"] = [add_email]
                    else:
                        add_to_set["email"] = add_email

                rem_email = input("Remover email (Enter para pular): ").strip()
                if rem_email:
                    pull_ops["email"] = rem_email

                add_tel = input("Adicionar telefone (Enter para pular): ").strip()
                if add_tel:
                    if usuario.get("telefone") is None:
                        campos["telefone"] = [add_tel]
                    else:
                        add_to_set["telefone"] = add_tel

                rem_tel = input("Remover telefone (Enter para pular): ").strip()
                if rem_tel:
                    pull_ops["telefone"] = rem_tel

                login = input("Atualizar login — 'null' para remover ou Enter para pular: ").strip()
                if login.lower() == "null":
                    campos["login"] = None
                elif login:
                    campos["login"] = login

                senha = getpass("Atualizar senha (Enter para pular): ")
                if senha:
                    campos["senha"] = senha

                operacoes = {}
                if campos:
                    operacoes["$set"] = campos
                if add_to_set:
                    operacoes["$addToSet"] = add_to_set
                if pull_ops:
                    operacoes["$pull"] = pull_ops

                if not operacoes:
                    print("Nenhum campo alterado.")
                else:
                    try:
                        usuario_collection.update_one({"_id": cpf}, operacoes)
                        print("Usuário atualizado:")
                        print(dumps(usuario_collection.find_one({"_id": cpf}, {"senha": 0}), indent=2, ensure_ascii=False))
                    except DuplicateKeyError:
                        print("Erro: já existe um usuário com esse login.")
                    except WriteError as e:
                        print("Erro: validador do banco:", e.details.get("errmsg"))

        case "4":
            id_texto = input("Digite o ID do curso: ").strip()
            while not id_texto.isdigit():
                id_texto = input("ID inválido. Insira um número inteiro: ").strip()
            id_curso = int(id_texto)

            curso = curso_collection.find_one({"_id": id_curso})
            if not curso:
                print("Curso não encontrado.")
            else:
                print("Documento atual:")
                print(dumps(curso, indent=2, ensure_ascii=False))

                campos = {}

                nome = input("Atualizar nome (Enter para pular): ").strip()
                if nome:
                    campos["nome"] = nome

                opcoes_turno = {"1": "Matutino", "2": "Vespertino", "3": "Noturno", "4": "Turno Indefinido"}
                escolha = input("Atualizar turno — 1-Matutino 2-Vespertino 3-Noturno 4-Turno Indefinido ou Enter para pular: ").strip()
                while escolha != "" and escolha not in opcoes_turno:
                    escolha = input("Opção inválida. Digite 1–4 ou Enter para pular: ").strip()
                if escolha:
                    campos["turno"] = opcoes_turno[escolha]

                campus = input("Atualizar campus — 'null' para remover ou Enter para pular: ").strip()
                if campus.lower() == "null":
                    campos["campus"] = None
                elif campus:
                    campos["campus"] = campus

                opcoes_grau = {"1": "Bacharelado", "2": "Licenciatura Plena"}
                escolha = input("Atualizar grau — 1-Bacharelado 2-Licenciatura Plena, 'null' para remover ou Enter para pular: ").strip()
                if escolha.lower() == "null":
                    campos["grau"] = None
                else:
                    while escolha != "" and escolha not in opcoes_grau:
                        escolha = input("Opção inválida. Digite 1, 2, 'null' ou Enter para pular: ").strip()
                    if escolha:
                        campos["grau"] = opcoes_grau[escolha]

                opcoes_nivel = {"1": "Graduação", "2": "Mestrado", "3": "Doutorado", "4": "Lato"}
                escolha = input("Atualizar nível — 1-Graduação 2-Mestrado 3-Doutorado 4-Lato, 'null' para remover ou Enter para pular: ").strip()
                if escolha.lower() == "null":
                    campos["nivel"] = None
                else:
                    while escolha != "" and escolha not in opcoes_nivel:
                        escolha = input("Opção inválida. Digite 1–4, 'null' ou Enter para pular: ").strip()
                    if escolha:
                        campos["nivel"] = opcoes_nivel[escolha]

                if not campos:
                    print("Nenhum campo alterado.")
                else:
                    try:
                        curso_collection.update_one({"_id": id_curso}, {"$set": campos})
                        print("Curso atualizado:")
                        print(dumps(curso_collection.find_one({"_id": id_curso}), indent=2, ensure_ascii=False))
                    except DuplicateKeyError:
                        print("Erro: já existe um curso com essa combinação de nome, turno, campus e nível.")
                    except WriteError as e:
                        print("Erro: validador do banco:", e.details.get("errmsg"))

        case _:
            print("Opção inválida, tente novamente!")


def delete():
    print("--EXCLUIR:--")
    print("1-ESTUDANTE")
    print("2-VINCULO")
    print("3-USUARIO")
    print("4-CURSO")
    opcao = input("Escolha uma opcao: ").strip()

    match opcao:

        case "1":
            matricula = input("Digite a matrícula do estudante: ").strip().upper()

            estudante = estudante_collection.find_one({"_id": matricula})
            if not estudante:
                print("Estudante não encontrado.")
            else:
                print("Documento que será excluído:")
                print(dumps(estudante, indent=2, ensure_ascii=False))

                if database.plano.find_one({"_id.matEstudante": matricula}):
                    print("O estudante possui plano de projeto; no esquema relacional mat_estudante "
                          "faz parte da PK de plano e não pode ser anulada. Remova o plano antes.")
                else:
                    n_vinculos = len(estudante.get("vinculos", []))
                    n_turmas = database.turma.count_documents({"cursas.matEstudante": matricula})
                    print(f"Impacto: {n_vinculos} vínculo(s) embutido(s) removido(s) junto; "
                          f"{n_turmas} turma(s) terão o registro em cursas removido.")

                    turmas_afetadas = [t["_id"] for t in database.turma.find(
                        {"cursas.matEstudante": matricula}, {"_id": 1}
                    )]

                    confirmacao = input("Confirmar exclusão? (s/n): ").strip().lower()
                    if confirmacao != "s":
                        print("Exclusão cancelada.")
                    else:
                        def _deletar_estudante(sessao):
                            database.turma.update_many(
                                {"cursas.matEstudante": matricula},
                                {"$pull": {"cursas": {"matEstudante": matricula}}},
                                session=sessao,
                            )
                            estudante_collection.delete_one({"_id": matricula}, session=sessao)

                        try:
                            with client.start_session() as sessao:
                                sessao.with_transaction(_deletar_estudante)
                            print(f"Estudante {matricula} excluído.")
                            print("Documento após exclusão:", estudante_collection.find_one({"_id": matricula}))
                            if turmas_afetadas:
                                print("Turmas afetadas (cursas após remoção):")
                                for t in database.turma.find({"_id": {"$in": turmas_afetadas}}, {"_id": 1, "cursas": 1}):
                                    print(dumps(t, indent=2, ensure_ascii=False))
                        except PyMongoError as e:
                            print("Erro durante a transação:", e)

        case "2":
            matricula = input("Digite a matrícula do estudante: ").strip().upper()

            id_texto = input("Digite o idvinculo a excluir: ").strip()
            while not id_texto.isdigit():
                id_texto = input("ID inválido. Insira um número inteiro: ").strip()
            idvinculo = int(id_texto)

            estudante = estudante_collection.find_one(
                {"_id": matricula, "vinculos.idvinculo": idvinculo},
                {"vinculos.$": 1},
            )
            if not estudante or not estudante.get("vinculos"):
                print("Vínculo não encontrado.")
            else:
                print("Vínculo que será excluído:")
                print(dumps(estudante["vinculos"][0], indent=2, ensure_ascii=False))

                confirmacao = input("Confirmar exclusão? (s/n): ").strip().lower()
                if confirmacao != "s":
                    print("Exclusão cancelada.")
                else:
                    try:
                        resultado = estudante_collection.update_one(
                            {"_id": matricula},
                            {"$pull": {"vinculos": {"idvinculo": idvinculo}}},
                        )
                        if resultado.modified_count == 1:
                            print("Vínculo excluído.")
                            atualizado = estudante_collection.find_one({"_id": matricula}, {"vinculos": 1})
                            print("Vínculos restantes:")
                            for v in atualizado.get("vinculos", []):
                                print(dumps(v, ensure_ascii=False))
                        else:
                            print("Vínculo não encontrado no momento da exclusão.")
                    except PyMongoError as e:
                        print("Erro ao excluir vínculo:", e)

        case "3":
            cpf = input("Digite o CPF do usuário (só números): ").strip()
            while not cpf.isdigit() or len(cpf) > 13:
                cpf = input("CPF inválido. Insira só números (até 13 dígitos): ").strip()

            usuario = usuario_collection.find_one({"_id": cpf}, {"senha": 0})
            if not usuario:
                print("Usuário não encontrado.")
            else:
                print("Documento que será excluído (senha omitida):")
                print(dumps(usuario, indent=2, ensure_ascii=False))

                n_estudantes = estudante_collection.count_documents({"cpf": cpf})
                n_professores = database.professor.count_documents({"cpf": cpf})
                print(f"Impacto: {n_estudantes} estudante(s) e {n_professores} professor(es) "
                      "terão o CPF anulado.")

                estudantes_afetados = [est["_id"] for est in estudante_collection.find({"cpf": cpf}, {"_id": 1})]
                professores_afetados = [prof["_id"] for prof in database.professor.find({"cpf": cpf}, {"_id": 1})]

                confirmacao = input("Confirmar exclusão? (s/n): ").strip().lower()
                if confirmacao != "s":
                    print("Exclusão cancelada.")
                else:
                    def _deletar_usuario(sessao):
                        estudante_collection.update_many(
                            {"cpf": cpf}, {"$set": {"cpf": None}}, session=sessao
                        )
                        database.professor.update_many(
                            {"cpf": cpf}, {"$set": {"cpf": None}}, session=sessao
                        )
                        usuario_collection.delete_one({"_id": cpf}, session=sessao)

                    try:
                        with client.start_session() as sessao:
                            sessao.with_transaction(_deletar_usuario)
                        print(f"Usuário {cpf} excluído.")
                        print("Documento após exclusão:", usuario_collection.find_one({"_id": cpf}))
                        if estudantes_afetados:
                            print("Estudantes com CPF anulado:")
                            for est in estudante_collection.find({"_id": {"$in": estudantes_afetados}}):
                                print(dumps(est, indent=2, ensure_ascii=False))
                        if professores_afetados:
                            print("Professores com CPF anulado:")
                            for prof in database.professor.find({"_id": {"$in": professores_afetados}}):
                                print(dumps(prof, indent=2, ensure_ascii=False))
                    except PyMongoError as e:
                        print("Erro durante a transação:", e)

        case "4":
            id_texto = input("Digite o ID do curso: ").strip()
            while not id_texto.isdigit():
                id_texto = input("ID inválido. Insira um número inteiro: ").strip()
            id_curso = int(id_texto)

            curso = curso_collection.find_one({"_id": id_curso})
            if not curso:
                print("Curso não encontrado.")
            else:
                print("Documento que será excluído:")
                print(dumps(curso, indent=2, ensure_ascii=False))

                n_vinculos = estudante_collection.count_documents({"vinculos.curso": id_curso})
                print(f"Impacto: {n_vinculos} estudante(s) terão vínculo(s) com o curso anulado.")

                estudantes_afetados = [est["_id"] for est in estudante_collection.find(
                    {"vinculos.curso": id_curso}, {"_id": 1}
                )]

                confirmacao = input("Confirmar exclusão? (s/n): ").strip().lower()
                if confirmacao != "s":
                    print("Exclusão cancelada.")
                else:
                    def _deletar_curso(sessao):
                        estudante_collection.update_many(
                            {"vinculos.curso": id_curso},
                            {"$set": {"vinculos.$[v].curso": None}},
                            array_filters=[{"v.curso": id_curso}],
                            session=sessao,
                        )
                        curso_collection.delete_one({"_id": id_curso}, session=sessao)

                    try:
                        with client.start_session() as sessao:
                            sessao.with_transaction(_deletar_curso)
                        print(f"Curso {id_curso} excluído.")
                        print("Documento após exclusão:", curso_collection.find_one({"_id": id_curso}))
                        if estudantes_afetados:
                            print("Estudantes com vínculo atualizado:")
                            for est in estudante_collection.find(
                                {"_id": {"$in": estudantes_afetados}}, {"_id": 1, "vinculos": 1}
                            ):
                                print(dumps(est, indent=2, ensure_ascii=False))
                    except PyMongoError as e:
                        print("Erro durante a transação:", e)

        case _:
            print("Opção inválida, tente novamente!")


def main():
    opcao = ""

    while opcao != "0":

        print("----MENU----")
        print("1-CREATE")
        print("2-READ")
        print("3-UPDATE")
        print("4-DELETE")
        print("0- Exit")
        opcao = input("Escolha uma opcao: ").strip()

        match opcao:

            case "1":  # creat
                create()
            case "2":  # read
                read()

            case "3":  # update
                update()

            case "4":  # delete
                delete()

            case "0":  # sair
                print("Saindo do sistema!")

            case _:  # caso default
                print("Opcao invalida, tente novamente!")


if __name__ == "__main__":
    main()
