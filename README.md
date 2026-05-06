# ILMembraneBERT: A Domain-Tailored Natural Language Processing Model for Automated Information Extraction in Membrane Separation
Separation process is the core link of chemical production, widely used in purification, resource recovery and environmental protection, etc., and the energy consumption accounts for about 45% of the total energy consumption of the industry. Membrane separation technology is getting more and more attention due to its advantages of low energy consumption, simple operation and easy regulation, in which the performance of membrane material is the key to determine the separation efficiency.

At present, a large amount of literature has reported the experimental data and industrial application cases related to membrane separation, which can truly reflect the performance of materials under different conditions, with wide coverage. The automatic extraction of unstructured information in the literature by natural language processing (NLP) technology can not only significantly improve the processing efficiency and reduce the labor cost, but also accelerate the data structuring and integration, which can help the research and application of membrane separation.

ILMembraneBERT is a model based on NLP technology for extracting membrane separation related information from the literature.
## Requirements

- Python(>=3)
    
Python modules（version used in this work）    

- pandas (2.0.3)
- numpy (1.24.3)
- scipy (1.10.1)
- transformers (4.46.3)
- datasets (2.19.1)
- torch (2.4.1)
- bs4 (0.0.2)
- requests (2.32.3)
 
## Project structure
```bash
root
|-- data        
|   |--membrane_fill_name.txt        // Filling material information
|   |--membrane_name.txt        // Membrane name information
|   |--membrane_material.txt        // Membrane material information
|   |--artical_information.xlsx        // Artical information
|-- dataset    
|-- unit // model training
|   |-- ILMembrane    // The model after training is completed
|   |-- scibert_scivocab_cased     // Pre-trained models
|   |-- get_sci-hub.py  //  Download article (PDF) 
|   |-- make_tag.py     //  Automatically label text with O
|   |-- model.py     // Training models
|   |-- model_application.py  // Extract membrane separation information from literature using a trained model 
|   |-- path.py  // Pathway 
|   |-- pdf_text.py     // Extract plain text from PDF
|   |-- read_excel_doi.py     // Reading DOI numbers from excel
|   |-- test_model.py  // Testing the trained model
|   |-- wordtojson.py  // Convert word documents into JSON format according to the paragraph
|   |-- write_excel.py  // Write the model extraction results to Excel
```
## Usage：
1、Place the PDF file to be processed in the data/pdf folder;
2、Run the pdf_text.py script to extract the plain text content from the PDF;
3、Run model_application.py script to process the extracted text;
The results will be saved in the . /data/result_json.
4、Run write_excel.py script to write the data to Excel ;
The results will be saved in the . /data/separation_membrane.xlsx.

## Test model (See test_model.py for details):
 text = "The TFN membrane was prepared by blending 0.5 wt% graphene oxide into polyamide. 
The membrane exhibited a water flux of 45 L/m2·h and a salt rejection of 98.2% at 25°C and 6 bar. 
The feed solution contained 1000 ppm NaCl, pH 7.0. The separation component was NaCl/water." ，
Membrane separation information:
Exports (See extracted_record.json for details)：
{
  "metadata": {
    "timestamp": "2026-05-05T18:29:49.074322",
    "model": "ILMembraneBERT",
    "source": "MembraneBERT"
  },
  "original_text": "The TFN membrane was prepared by blending 0.5 wt% graphene oxide into polyamide. \nThe membrane exhibited a water flux of 45 L/m²·h and a salt rejection of 98.2% at 25°C and 6 bar. \nThe feed solution contained 1000 ppm NaCl, pH 7.0. The separation component was NaCl/water.",
  "extracted_data": {
    "membrane_name": "TFN",
    "fill_ratio": "5 wt%",
    "membrane_material": "grapheneoxide polyamide",
    "separation_component": "water nacl",
    "flux": "45",
    "flux_unit": "l / m2 · h",
    "selectivity": "98 . 2 %",
    "temperature": "25°c",
    "pressure": "6BAr",
    "concentration": "1000 ppm",
    "ph": "7 . 0",
    "separation_system": "na cl / water"
  }
}
  ```
