<?php
require_once('header.inc');
?>
<!doctype HTML>
<html>
<head>
<meta charset="UTF-8">
<meta name="robots" content="noindex,nofollow">
<title>YouTube Channel ID cleaner for Wikidata - The logfile</title>
<meta name="description" content="Simple PHP script that uses Wikidata SPARQL to find incorrect values for Wikidata property P2397 and checkes the Google YouTube API to check for the correct values and accordingly updates Wikidata using the Wikidata API. The logfile from those actions.">
</head>
<body>
<h1>YouTube Channel ID cleaner for Wikidata - The logfile</h1>
<?php
$logfile='ytcleaner.tsv';
if (file_exists($logfile))
{
	try
	{
		$file=fopen($logfile,'rb');
		while(!feof($file))
		{
			$logcontents[]=fgetcsv($file,0,$delimiter="\t");
			
		}
		array_pop($logcontents);
		echo ('<table><thead><th>Datum</th><th>Item</th><th>Found value</th><th>Corrected value</th><th>Correction accepted?</th></thead>');
		for($i=1;$i++;count($logcontents)-1) //We don't need the first line
		{
			$date=new DateTime::createFromFormat('Y-m-d H:i T',$logcontents[$i][0]);
			$date=$date->format("d-m-Y H:i T");
			echo('<tr><td>'.$date.'</td><td><a href="'.$logcontents[$i][1].'">'.$logcontents[$i][1].'</a></td><td>'.htmlentities($logcontents[$i][2]).'</td><td>'.htmlentities($logcontents[$i][3]).'</td><td>'.htmlentities($logcontents[$i][4]).'</td></tr>'."\r\n");
		}
		echo ('</table>')
	}
	catch (Exception $e)
	{
		trigger_error('Probleem met logfile: '.$e->getMessage());
	}
}
else
{
	echo("<p>Er is geen logfile aangetroffen.</p>\r\n<p>Keer <a href=\"index.php\">terug</a> naar de hoofdpagina.</p>");
}
?>
</body>
</html>
