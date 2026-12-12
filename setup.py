from pathlib import Path

from setuptools import setup

here = Path(__file__).parent


def read(name):
    return (here / name).read_text(encoding='utf-8')


# Get the version number from the package
for line in read('Products/ZPsycopgDA/__init__.py').splitlines():
    if line.startswith('__version__'):
        version = line.split()[-1].replace("'", '')
        break
else:
    raise ValueError('__version__ not found')

long_description = (
    read('README.rst')
    + '\n'
    + 'Contributors\n'
    + '============\n'
    + '\n'
    + read('CONTRIBUTORS.txt')
    + '\n'
    + read('CHANGES.txt')
    + '\n'
)

setup(
    name='Products.ZPsycopgDA',
    version=version,
    description='Zope bindings for psycopg2.',
    long_description=long_description,
    # Get more strings from
    # https://pypi.org/classifiers/
    classifiers=[
        'Development Status :: 5 - Production/Stable',
        'Programming Language :: Python',
        'Programming Language :: Python :: 3',
        'Framework :: Zope',
        'License :: OSI Approved :: '
        'GNU Library or Lesser General Public License (LGPL)',
        'Topic :: Database',
    ],
    keywords='',
    author='Federico Di Gregorio',
    author_email='fog@initd.org',
    url='http://initd.org/psycopg/',
    license='GPL with exceptions or ZPL',
    packages=['Products.ZPsycopgDA'],
    namespace_packages=['Products'],
    package_dir={'': '.'},
    package_data={'Products.ZPsycopgDA': ['dtml/*', 'icons/*']},
    include_package_data=True,
    zip_safe=False,
    install_requires=[
        'setuptools',
    ],
)
