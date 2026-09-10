"""Read the issuer's public newspaper disclosures after its own site returned418."""
import aer_suspension_sources as worker
worker.URLS={
 'may_notice':'https://epaper.stcn.com/att/202303/31/5289a946-b593-45af-861c-d67a4c516868.pdf',
 'june_result':'https://pdf.dfcfw.com/pdf/H2_AN202306011587449056_1.pdf',
 'september_notice':'https://epaper.stcn.com/att/202309/06/c292d159-f6e5-4fb7-bc95-0a13c2e4caab.pdf',
 'october_result':'https://epaper.stcn.com/att/202310/13/593db690-d6da-4450-8682-d5fd519e93f5.pdf'}
if __name__=='__main__':worker.main()
