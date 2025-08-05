from datasets import load_dataset
from tqdm import tqdm
import os

dataset = load_dataset("adversarial_qa", "adversarialQA", split="train")


# Create a folder to store the text files
output_dir = "knowledge_base"
os.makedirs(output_dir , exist_ok=True)

# How many files and how many Q&A per file
num_files = 20
qas_per_file = 15

# Shuffle and truncate the dataset
faq_items = dataset.shuffle(seed=42).select(range(num_files * qas_per_file))

# Write to text files
for i in tqdm(range(num_files)):
    file_path = os.path.join(output_dir, f"faq_topic_{i+1}.txt")
    with open(file_path, "w", encoding="utf-8") as f:
        for j in range(qas_per_file):
            item = faq_items[i * qas_per_file + j]
            question = item["question"].strip()
            answer = item["answers"]["text"][0].strip()
            
            f.write(f"Q: {question}\n")
            f.write(f"A: {answer}\n\n")


print(f" Done! Generated {num_files} files in {output_dir}/.")

