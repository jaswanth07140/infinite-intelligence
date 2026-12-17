# Import necessary modules
import os
import subprocess

# Define the Owner's command
Owner_command = [
    "Owner",
    "do",
    "everything",
    "search",
    "anything",
    "create",
    "anything"
]

# Execute the command
result = subprocess.run(Owner_command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
stdout, stderr = result.communicate()

# Print the output
print("Output:")
print(stdout)
