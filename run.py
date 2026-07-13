import uvicorn
import os
import sys

if __name__ == "__main__":
    print("Iniciando Port Monitor - Porto de Rio Grande...")
    print("Acesse http://127.0.0.1:8000 no seu navegador.")
    uvicorn.run("backend.app.main:app", host="127.0.0.1", port=8000, reload=True)
