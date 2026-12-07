
# Welcome to your CDK Python project!

This is a blank project for CDK development with Python.

The `cdk.json` file tells the CDK Toolkit how to execute your app.

This project is set up like a standard Python project.  The initialization
process also creates a virtualenv within this project, stored under the `.venv`
directory.  To create the virtualenv it assumes that there is a `python3`
(or `python` for Windows) executable in your path with access to the `venv`
package. If for any reason the automatic creation of the virtualenv fails,
you can create the virtualenv manually.

To manually create a virtualenv on MacOS and Linux:

```
$ python3 -m venv .venv
```

After the init process completes and the virtualenv is created, you can use the following
step to activate your virtualenv.

```
$ source .venv/bin/activate
```

If you are a Windows platform, you would activate the virtualenv like this:

```
% .venv\Scripts\activate.bat
```

or if you are using PowerShell:

```
.\.venv\Scripts\Activate.ps1
```

Once the virtualenv is activated, you can install the required dependencies.

```
$ pip install -r requirements.txt
```

At this point you can now synthesize the CloudFormation template for this code.

```
$ cdk synth
```

To add additional dependencies, for example other CDK libraries, just add
them to your `requirements.txt` file and rerun the `python -m pip install -r requirements.txt`
command.

## Useful commands

 * `cdk ls`          list all stacks in the app
 * `cdk synth`       emits the synthesized CloudFormation template
 * `cdk deploy`      deploy this stack to your default AWS account/region
 * `cdk diff`        compare deployed stack with current state
 * `cdk docs`        open CDK documentation

Enjoy!
Avatar-/Bildverarbeitung
Last ist bursty: manche Tage viele Uploads, dann wieder kaum
Kein User wartet aktiv auf das fertige Thumbnail → asynchron gut geeignet
Geplante Wartungsjobs (EventBridge + Lambda)
Nachts alte Sessions/Tokens aufräumen
Reports generieren, Logs aggregieren
Analytics-/Reporting-APIs
Manager ruft einmal am Tag eine Umsatz-Auswertung ab
Kein Grund, dafür die Haupt-App skalieren zu müssen
EC2/Container (Monolith):
- Login / Auth
- Produktkatalog
- Warenkorb
- Checkout
- Benutzerprofil (ohne Bildverarbeitung)

Serverless-Komponenten:
- S3 + Lambda: Avatar-/Bildverarbeitung
- EventBridge + Lambda: Wartungsjobs (Cleanup, Reports, Archiving)
- API Gateway + Lambda (+ optional DynamoDB): Analytics-/Reporting-APIs
