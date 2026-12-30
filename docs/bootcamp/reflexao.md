**1-** A FONTE cita doc_id e seção porque a resposta é extrativa: o assistente não interpreta, só recupera, então o colaborador precisa verificar o trecho original. Isso importa porque o corpus tem POL-004 revogada convivendo com sua versão vigente: sem citação, ninguém saberia se lê a regra atual ou a antiga. 
Numa empresa real, esse é o risco mais grave: alguém tomar uma decisão (ex.: dias de home office) com base numa política revogada, com total confiança, porque o texto "parece" certo. Por isso a regra de vigência filtra revogados antes do ranqueamento (`busca.py`), e a FONTE sempre aparece.


**2-** A decisão mais difícil foi definir o threshold, porque diferente do chunking e do pré-processamento, ele depende de um trade-off entre falsos positivos e falsos negativos.
Fiz uma varredura entre 0,00 e 0,60 e observei que valores de 0,01 a 0,33 separavam corretamente as 9 perguntas positivas da P10. Como vários valores funcionavam, escolhi 0,33 (limite superior) por postura conservadora.

A ideia é priorizar segurança: em um ambiente real, é preferível o assistente não responder quando a evidência é insuficiente do que responder com confiança algo incorreto. Um threshold muito baixo aumentaria justamente esse risco.


**3-** Com um LLM, eu mudaria principalmente a etapa de resposta. Em vez de mostrar o chunk bruto, o modelo poderia reescrever e combinar as informações recuperadas em uma resposta mais natural, mantendo a FONTE obrigatória. Isso melhoraria a experiência principalmente quando uma pergunta depende de mais de um chunk ou quando os trechos recuperados são fragmentados.

O principal novo risco seria a alucinação. O LLM poderia combinar informações de documentos diferentes e gerar uma resposta plausível, mas incorreta. Por exemplo, poderia misturar a POL-004, que está revogada, com a POL-005, que está vigente.Por isso, o filtro de vigência continuaria sendo importante mesmo com um LLM.

