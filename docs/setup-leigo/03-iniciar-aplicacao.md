# Passo 3 — Iniciar a aplicação

Agora a instalação foi concluída e o super administrador foi criado ou será criado no processo de setup.

## Rodar o servidor

Se estiver dentro da pasta do projeto:

```bash
cd <caminho-do-projeto>
uv run python manage.py runserver 127.0.0.1:8000
```

Se estiver em outro computador e já clonou o projeto:

```bash
git clone <url-do-repositorio>
cd <nome-do-repositorio>
uv run python manage.py runserver 127.0.0.1:8000
```

A aplicação ficará disponível em:

- http://127.0.0.1:8000/
- http://127.0.0.1:8000/admin/

## Fazer login

Use as credenciais do super admin que você registrou e guardou.

> Importante: essa conta é a porta de entrada administrativa. Não perca a senha.
> Não existe recuperação automática no fluxo inicial.

## Checklist final

- [ ] Python 3.13+ instalado
- [ ] `uv` instalado
- [ ] `.env` criado
- [ ] migrações aplicadas
- [ ] PostgreSQL/pgvector validados se o modo full foi usado
- [ ] Neo4j validado se o modo full foi usado
- [ ] usuário admin registrado e guardado em local seguro
- [ ] servidor iniciado
- [ ] aplicação acessível no navegador

## Aplicação pronta

Se todos os itens acima estiverem concluídos, a aplicação está pronta para iniciar.

## Modo dev vs full

- Modo dev: mais simples e rápido, foco em uso local e teste inicial
- Modo full: infraestrutura completa para PostgreSQL, Neo4j e analítica avançada

## Se quiser continuar com infraestrutura completa

Use o Docker Compose do projeto para subir os serviços e ajustar o `.env` conforme necessário.
