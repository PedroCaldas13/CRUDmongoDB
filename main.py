from _pyrepl.commands import delete
from venv import create

from dotenv import load_dotenv, find_dotenv
import os
from pymongo import MongoClient

#connection
load_dotenv(find_dotenv())
connection_string = os.getenv("MONGODB_URI")
client = MongoClient(connection_string)

try:
    #testar conexao
    client.admin.command("ismaster")
    print("Connected to MongoDB")

    dbs = client.list_database_names() #seleciono o database universidade
    database = client.universidade
    collection = database.list_collection_names()

    opcao = -1

    while opcao !=0 :

        print("----MENU----")
        print("1-CREATE")
        print("2-READ")
        print("3-UPDATE")
        print("4-DELETE")
        print("0- Exit")
        valor = int(input("Escolha uma opcao: "))

        match opcao:

            case 1: #creat
                create()
                break
            case 2: #read
                read()
                break

            case 3:#update
                update()
                break

            case 4: #delete
                delete()
                break


            case 0: #sair
                print("Saindo do sistema!")
                break

            case _: #caso default
                print("Opcao invalida, tente novamente!")


except ConnectionError as e:
    print(f"Falha ao conectar com o mongoDB: {e}")


def create(collection ): #vou fazer uma funcao geral, que vai receber a colecao e a partir dela vai ver por onde seguir

    print("--INSERIR EM:--")
    print("1-ESTUDANTE")
    print("2-VINCULO")
    print("3-USUARIO")
    print("4-CURSO")
    opcao = int(input("Escolha uma opcao: "))

    match opcao:

        case 1:

        case 2:

        case 3:

        case 4:

        case _:
            print("Opcao invalida, tente novamente!")



