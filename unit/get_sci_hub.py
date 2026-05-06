from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.chrome.service import Service
import os
from unit.read_excel_dio import get_doi
from selenium import webdriver
from selenium.webdriver.common.by import By
import time


# Request headers
header = {
    'authority': 'www.bing.com',
    'sec-ch-ua': 'Microsoft Edge";v="131", "Chromium";v="131", "Not_A Brand";v="24',
    'sec-ch-ua-mobile': '?0',
    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0',
    'sec-ch-ua-arch': '"x86"',
    'sec-ch-ua-full-version': '131.0.2903.112',
    'sec-ch-ua-platform-version': '15.0.0',
    'sec-ch-ua-bitness': '"64"',
    'sec-ch-ua-model': '',
    'sec-ch-ua-platform': '"Windows"',
    'accept': 'image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8',
    'sec-fetch-site': 'same-origin',
    'sec-fetch-mode': 'no-cors',
    'sec-fetch-dest': 'image',
    'referer': 'https://www.bing.com/search?q=web+of+science&form=ANSPH1&refig=676b74161c314b7b9bf235c5ca1e3192&pc=U531&pq=web&pqlth=3&assgl=14&sgcn=web+of+science&qs=HS&smvpcn=0&swbcn=10&sc=10-3&sp=1&ghc=0&cvid=676b74161c314b7b9bf235c5ca1e3192&clckatsg=1&hsmssg=0',
    'accept-language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
    'cookie': 'MUID=1D852ABCFF1260AC2C7B3E58FE6161ED; MUIDB=1D852ABCFF1260AC2C7B3E58FE6161ED; SRCHD=AF=NOFORM; SRCHUID=V=2&GUID=E1814B1800DC4E2A8C22CF417A59A702&dmnchg=1; MSPTC=knLsmHnS0JV7_KBje1oJn-Rh7A-eqS59agFzH3nL7Cc; MMCASM=ID=B1A4CDF3BA0A447398D140A440200795; ANON=A=9F5E37B834E1B00236F2493BFFFFFFFF&E=1e98&W=1; PPLState=1; KievRPSSecAuth=FABKBBRaTOJILtFsMkpLVWSG6AN6C/svRwNmAAAEgAAACMe9St8c/XFbCATXUasJCMr3Ee8C3toP8bQ63C92OmLw9GUG2VPBADMufCMLrCP7CPuxLNmGweTAPDGZ8/NCkIUFNi+Js5QFIDewOilrhAy6zADEWFwA65UOjEMDsHzN+Vy/W8rujNTAJBNid8pyajn34YRgqg5OpvPpuSTHtCoZCWBpO1vfZtMAUYGgYW8Kybd4R8VPP37PHLyc7vPL4FxvSeGWQkLsgwbVC0EP/1TTh2JCZUTqZ0CJuzBN9U+vogeXc/1CiAevhL6V0kYLa4C8lYDnhOEN35x/lInX1fPLbnwz3vNN4tNddjf6KuDKgXhGBZ7TH8JgBM6yTDn7Q6MKDL9R1hX6GDb8JJn00NhfL6+N2wj9WZp5ggOuY/W/oHP8BzJODABSvip9GGEXWVGIndh9lKXbRArpWkU2mSOv+A5G4JwPgWMkHmHXk4hPW1iPPpvuFtExfbqnhDRE8UoYgLDxxSc5ol/asW9gA05H8cUKYAqoa35LBDBy1lBWgxCnx2uyTrQIyHn0yoak7D9acgXlIVvY2UnA8BMlQc1PtNxND7ZgjldZSqJMnSM8no6jbESI5Ti+RvVYtseOcQcKgpw3uzj8LLLXldDAa95Py03ZIJCPcS7KMnt+UH85a3g2lzrEQImy1hFt4le+XPM9vFED52+NTABw19uK9nerE2dTaceguBDUo4URj5W2RI4yAjlCNw9zTJnvByWwT+upSP948/9oAGtGNEaPEvV3XBGz361AGDQ1sth0mypZkJEp05bfm4DYRk4g4uBHaw53iYHnmSXw0E6rMllfkwcp6GyRlGNtunDIHNHUxFV4/yg4mLlD+6AcXoIMLbadsRXzSwRYmhbiiwZZBKwD7HRwq5A+SdHnpxIayuLqQUFg8q9NTgCUmgXkHgxaabniZdoVmdO9Dq426bE/jdWsr6VSD2TnrWc6j1VWqsiTfybOShq1Im/S8tw3r5kcHHWOKzUGCECx7720iv6J5TLiohhLL+EJSojtJBRZ5IbwT14/7QTBP4rCIgtnlyQv2eAPje2b5WmwCngyK/4z8YlcvF0o7BNBzzLUghoMU1PRwWHfiKUuTmD4MJGKRVWGib8kpzX2J7PxBpY0NM5qU6PWdLNFV9DXL25wBGnHCXiCaGzjsf/o5xQFi1LeEbJj0TbRr+zp1bEO/kKkPM/LlC7dRgprW62Y6SMegZbdhJHKaItr9o1SdJKM3EsHt0tRqRn7krJg8pPHKAVSUIMo2kXg1+tOmk26iNbHTCtBjPDs7YoMygGs0q5DQW850e14of9gogn4GX9fdLmzQn7O6s2858KcK+0pkfHJmR+JSV7UGlRxWhLV9KfZ9vSfAQv0nU28OzglbtXaJVrCzSw2hPf++EtbAEUUALRtiTzVeC9RezhDRh7H+3nYnmLu; WLID=4s0myPtQh2jqY253rgnVvPIePtyvGbo7sABn8YemiESdca3QI7gxMq5s/k6YZMoFzUDZ0yCcPqtgN5tjyA6ONRfiayI8fpx1qLBcKi0bwf0=; _UR=QS=0&TQS=0&Pn=0; _HPVN=CS=eyJQbiI6eyJDbiI6MSwiU3QiOjAsIlFzIjowLCJQcm9kIjoiUCJ9LCJTYyI6eyJDbiI6MSwiU3QiOjAsIlFzIjowLCJQcm9kIjoiSCJ9LCJReiI6eyJDbiI6MSwiU3QiOjAsIlFzIjowLCJQcm9kIjoiVCJ9LCJBcCI6dHJ1ZSwiTXV0ZSI6dHJ1ZSwiTGFkIjoiMjAyNC0xMi0xM1QwMDowMDowMFoiLCJJb3RkIjowLCJHd2IiOjAsIlRucyI6MCwiRGZ0IjpudWxsLCJNdnMiOjAsIkZsdCI6MCwiSW1wIjo0LCJUb2JuIjowfQ==; WLS=C=3a8cc588bdb77b5e&N=; ak_bmsc=94C1170661FFF7600F5E2671C999A48F~000000000000000000000000000000~YAAQ0N81FwSQiOKTAQAALFbd/Rqzjw/VIVIzaEQixdDeRrnBKGJPVvib+pjRx9JOUKp1JnpRjucrpqP86hKHC3ZmdcATnXEbc4k+JwtTQ2b5DOB43ROQ8AnzBB6xB3cNVyeA6rYeJxRyTTiX0078t2hUP+gCPLD6d3ZE10JUgfFo9rGUWn+RZ4GDlZZBHhWzyQX3NKO2M6miD43sMgejMF8jMI3liN3PqukGIbYo22Ewq78jvqEIiW1ukShl5BPjgNfeKhghUtucaj1yKZiAkhrSHleJ7L8mEpbNslqOVudtHqASDNGq0x3PY9dabMMec3Vr1jnLhQZnLt/m1sM55G2zGT12lAv3am3mIhTzPRVtoDKtqwl5AMw4TIDW1iTjPvNaHeACCLI=; _Rwho=u=d&ts=2024-12-25; _EDGE_S=SID=175792C25F21685D333887A25E7F6932&mkt=en-us; SNRHOP=I=&TS=; _U=1I-wVdTGHJNdztxffWnjw445edCga9GA30ShMnX7HaysWD-ePro2CUhutCpp--5u7bZ4A3VT2mAAV-p_WG_4m67srcPO7eZoVX7oMDb7bHwR96_U3YOV-iN82-iCA8-QQcFVA6EFRKEhDI-RY1ee7t4DNVEbuwHZEXG4FNFO_-ZI4kg5CZ_0OHAQrZSktJT44mSeH1OM48GB4BkjeRAtRxQ; _SS=SID=175792C25F21685D333887A25E7F6932&PC=U531&R=48&RB=48&GB=0&RG=0&RP=48; SRCHUSR=DOB=20240823&T=1735135499000&POEX=W; USRLOC=HS=1&ELOC=LAT=20.060932159423828|LON=110.32207489013672|N=%E7%BE%8E%E5%85%B0%E5%8C%BA%EF%BC%8C%E6%B5%B7%E5%8D%97%E7%9C%81|ELT=2|&CLOC=LAT=20.05844135418441|LON=110.3261506643558|A=733.4464586120832|TS=241225130041|SRC=W&BID=MjQxMjI1MjEwMDM4X2MyYTgwMzk0MGUwZDNkY2FlMTU0ZTc3MTU1MGE3Mjc5YjBmMWVjMGIxYjY4MjlmMmRlODQ2NjE0MjYyZGUxNGY=; _RwBf=mta=0&rc=48&rb=48&gb=0&rg=0&pc=48&mtu=0&rbb=0.0&g=0&cid=&clo=0&v=5&l=2024-12-25T08:00:00.0000000Z&lft=0001-01-01T00:00:00.0000000&aof=0&ard=0001-01-01T00:00:00.0000000&rwdbt=-62135539200&rwflt=-62135539200&o=0&p=MSAAUTOENROLL&c=MR000T&t=382&s=2024-08-19T02:44:01.4033191+00:00&ts=2024-12-25T14:13:27.0261357+00:00&rwred=0&wls=0&wlb=0&wle=1&ccp=2&cpt=0&lka=0&lkt=0&aad=0&TH=&e=Y7pQTXkmDlLNSjqOTb-UfO2NKppTtSVJbx67m3iISbxCsDy8Ig1zMnmLV8plq4fSMX0lXLAlKEkB-Mi_FsxaWQ&A=&rwaul2=0; _C_ETH=1; GC=cwMTtB_CLrw8aT_0DI2agSBDvBwxEATgxl6RXflErSsoP90cuJL-P8vfDKdixl53DcfindCp4mrEwsau2GN6ZA; dsc=order=Video; SRCHHPGUSR=SRCHLANG=zh-Hans&PV=15.0.0&BZA=0&DM=0&NTWKTYP=3g&BRW=S&BRH=M&CW=1104&CH=907&SCW=1164&SCH=2989&DPR=1.5&UTC=480&EXLTT=11&AV=14&ADV=14&RB=0&MB=0&HV=1735136014&PRVCW=1659&PRVCH=907&IG=38CD05F6AC054B9FB33C6AFC13AB7CA8&CIBV=1.1816.0'
}


# Launch browser
driver = webdriver.Chrome()


def download_paper(doi, path):
    # Replace illegal characters in DOI
    sanitized_doi = doi.replace("/", "_").replace(":", "_")
    """ Download article PDF by DOI """
    url = "https://www.sci-hub.ren/" + doi + "#"

    chrome_options = webdriver.ChromeOptions()
    prefs = {
        "download.default_directory": path,  # Specify download path
        # "download.prompt_for_download": False,          # Disable download popup
        "download.directory_upgrade": True,             # Auto create directory
        "safebrowsing.enabled": True                    # Enable safe browsing
    }
    chrome_options.add_experimental_option("prefs", prefs)
    service = Service(r"D:\chromedriver-win64\chromedriver.exe")

    driver = webdriver.Chrome(service=service, options=chrome_options)
    driver.get(url)

    time.sleep(5)

    # Find PDF download link
    try:
        download_button = driver.find_element(By.XPATH, '/html/body/div[3]/div[1]/button')
        ActionChains(driver).move_to_element(download_button).perform()
        # Click the button
        download_button.click()

        print(f"Download initiated for DOI: {doi}")
        time.sleep(20)
        # Check if file was downloaded successfully
        downloaded_files = os.listdir(path)
        if not downloaded_files:
            print(f"File failed to download to specified directory: {path}")
        else:
            print(f"File successfully downloaded and renamed as: {sanitized_doi}.pdf")
    except Exception as e:
        print(f"Unable to find PDF link: {e}")
        driver.quit()


def main():
    download_folder = "E:\separation_membrane"
    os.makedirs(download_folder, exist_ok=True)
    dois = get_doi()  # Assume get_doi() returns a list of DOIs
    for doi in dois:
        download_paper(doi, download_folder)
        time.sleep(1)  # Avoid too frequent requests


if __name__ == "__main__":
    main()
