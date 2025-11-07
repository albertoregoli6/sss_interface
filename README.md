Pacchetto ROS per l'utilizzo dell'interfaccia SSS.

Requisiti:
- ROS Melodic
- Marta_msgs
- Python 3.8
- Libreria Flask per Python 3.8
- Google Earth Pro (installato sul PC)

Per utilizzare questo pacchetto eseguire il file .sh "sss_interface.sh". Esso aprirà due terminali e Google Earth Pro:
1) terminale per visualizzazione ROS delle waterfall image
2) terminale per il server che fa da ponte ROS - Google Earth
3) Google Earth per visualizzare nel mondo i punti osservate con il SSS

Per visualizzare i punti nel mondo seguire la procedura:
1) premere con il mouse il punto di interesse o più punti sulla waterfall image
2) premere il tasto S fino a che non viene salvato il .json
3) in modo automatico i punti saranno sulla mappa