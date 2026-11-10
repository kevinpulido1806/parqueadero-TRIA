**PRUEBAS PARQUEADERO - TRIA**



Se realizaron las primeras pruebas de log in, se observo que los usuarios se registraban antes de escanear el código QR de Microsoft authenticator, luego de eso, cualquier código que suministraba el authenticator servía para ingresar, ya que el limite de tiempo estaba de 60 a 90 segundos para el vencimiento de los códigos, se realizaron los cambios actuales, que consisten en utilizar correos reales a los que se enviaran un código de verificación, además de eso, se realizo una doble autenticación de Microsoft authenticator, así mitigando el spam de correos falsos que saturen la base de datos.

