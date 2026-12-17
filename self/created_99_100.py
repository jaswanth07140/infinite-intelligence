# created_99.py

# Let Owner do everything he wants
def create_file(filename):
    with open(filename, 'w') as file:
        file.write("This is a new file created by Owner.")

create_file("newfile.txt")
