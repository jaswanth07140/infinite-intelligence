from datetime import datetime
from typing import *
from os import path, mkdir

def generate_file(path, content):
    with open(path, 'w') as file:
        file.write(content)

def create_file夹(path):
    if not path.exists():
        mkdir(path)

def read_file(path):
    if path.exists():
        with open(path, 'r') as file:
            return file.read()

def write_file(path, content):
    generate_file(path, content)
